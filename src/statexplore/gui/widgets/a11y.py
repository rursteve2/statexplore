"""Keyboard and screen-reader defaults shared by every page and dialog (v1.8.0 44D, MA-040).

- `on_show(widget)`: called once per widget when it is first shown (by the application filter of widgets.precision):
  Tab leaves tables and text fields, read-only texts can be read and copied with the keyboard, and a field without a
  name of its own is given the label of its row, its placeholder or the title of its section.
- `order_focus(page)`: Tab follows the reading order of the layouts, whatever order the widgets were created in.
- `FOCUS_STYLE`: a visible frame for the widgets that Qt styles draw the same with and without the focus.
Nothing here changes a visible text or a result.
"""
from __future__ import annotations

import re
from typing import Iterator

from PySide6.QtCore import Qt
from PySide6.QtGui import QTextDocument
from PySide6.QtGui import Qt as GuiQt
from PySide6.QtWidgets import (
    QAbstractItemView, QAbstractScrollArea, QAbstractSlider, QAbstractSpinBox, QBoxLayout, QComboBox, QDialog,
    QFormLayout, QGridLayout, QGroupBox, QLabel, QLayout, QLineEdit, QPlainTextEdit, QScrollArea, QScrollBar,
    QSplitter, QStackedWidget, QTableView, QTabWidget, QTextBrowser, QTextEdit, QTreeView, QWidget,
)

PART = "sx_part"            # property: what this widget is inside a composite ("search", "level filter", ...)
_DONE = "sx_a11y"
_FIELDS = (QComboBox, QLineEdit, QAbstractSpinBox, QTextEdit, QPlainTextEdit, QAbstractItemView, QAbstractSlider)

# the same width as the native frame, so taking the focus never moves or re-wraps the content
FOCUS_STYLE = "QAbstractScrollArea:focus { border: 1px solid #1f5fa8; }\n"


def plain(text: str) -> str:
    """A label's text as it is read: no markup, no mnemonic, no trailing colon."""
    if GuiQt.mightBeRichText(text):
        doc = QTextDocument()
        doc.setHtml(text)
        text = doc.toPlainText()
    else:
        text = re.sub(r"&(.)", r"\1", text) if "&" in text and not re.search(r"&\s", text) else text
    return re.sub(r"\s+", " ", text).strip().rstrip(":").strip()


# ---- names ----------------------------------------------------------------------------------------------------------

def _row_label(w: QWidget) -> QLabel | None:
    """The label directly before `w` in its form row or horizontal row."""
    parent = w.parentWidget()

    def search(lay: QLayout | None):
        if lay is None:
            return None
        i = lay.indexOf(w)
        if i >= 0:
            if isinstance(lay, QFormLayout):
                return lay.labelForField(w)
            if isinstance(lay, QBoxLayout) and lay.direction() == QBoxLayout.LeftToRight and i > 0:
                return lay.itemAt(i - 1).widget()
            return None
        for k in range(lay.count()):
            sub = lay.itemAt(k).layout()
            if sub is None:
                continue
            hit = search(sub)
            if hit is None and isinstance(lay, QFormLayout) and sub.indexOf(w) == 0:
                hit = lay.labelForField(sub)          # the first field of a row that holds several
            if hit is not None:
                return hit
        return None

    lab = search(parent.layout()) if parent is not None else None
    return lab if isinstance(lab, QLabel) and lab.focusPolicy() == Qt.NoFocus and plain(lab.text()) else None


def context(w: QWidget) -> str:
    """What the widget belongs to: the row label of a composite around it, the title of its section, or its tab."""
    p = w.parentWidget()
    while p is not None and not p.isWindow():
        if p.accessibleName():                        # a composite that says itself what it is
            return p.accessibleName()
        if isinstance(p, QGroupBox) and p.title():
            return plain(p.title())
        lab = _row_label(p)
        if lab is not None:
            return plain(lab.text())
        up = p.parentWidget()
        tabs = up.parentWidget() if isinstance(up, QStackedWidget) else None
        if isinstance(tabs, QTabWidget):
            return plain(tabs.tabText(tabs.indexOf(p)))
        p = up
    return plain(p.windowTitle()) if isinstance(p, QDialog) else ""


def name_field(w: QWidget) -> None:
    """Gives a field without an accessible name the name a sighted user reads for it."""
    if w.accessibleName():
        return
    part = w.property(PART)
    if part:
        about = context(w)
        w.setAccessibleName(f"{about}: {part}" if about else str(part)[:1].upper() + str(part)[1:])
        return
    lab = _row_label(w)
    if lab is not None:
        if lab.buddy() is not w:                      # a form row is already bound by Qt
            w.setAccessibleName(plain(lab.text()))
        return
    name = (plain(w.placeholderText()) if isinstance(w, QLineEdit) else "") or context(w)
    if not name and isinstance(w, QTextBrowser):
        name = "Results"
    if name:
        w.setAccessibleName(name)


# ---- first show -----------------------------------------------------------------------------------------------------

def on_show(w: QWidget) -> None:
    if not isinstance(w, _FIELDS) or w.property(_DONE) or w.isWindow():
        return
    w.setProperty(_DONE, True)
    if isinstance(w, QScrollBar) or w.objectName().startswith("qt_") \
            or isinstance(w.parentWidget(), (QComboBox, QAbstractSpinBox)):
        return
    if isinstance(w, (QTableView, QTreeView)):
        w.setTabKeyNavigation(False)                  # the arrow keys move between cells, Tab leaves the table
    elif isinstance(w, (QTextEdit, QPlainTextEdit)):
        if w.isReadOnly():
            w.setTextInteractionFlags(w.textInteractionFlags() | Qt.TextSelectableByKeyboard)
        else:
            w.setTabChangesFocus(True)
    name_field(w)


# ---- Tab order ------------------------------------------------------------------------------------------------------

def _layout_widgets(lay: QLayout) -> Iterator[QWidget]:
    idx = range(lay.count())
    if isinstance(lay, QFormLayout):
        def key(i):
            row, role = lay.getItemPosition(i)
            return row, role.value
        idx = sorted(idx, key=key)
    elif isinstance(lay, QGridLayout):
        idx = sorted(idx, key=lambda i: tuple(lay.getItemPosition(i)[:2]))
    for i in idx:
        item = lay.itemAt(i)
        if item.widget() is not None:
            yield item.widget()
        elif item.layout() is not None:
            yield from _layout_widgets(item.layout())


def _children(w: QWidget) -> list[QWidget]:
    if isinstance(w, QTabWidget):
        return [w.tabBar()] + [w.widget(i) for i in range(w.count())]
    if isinstance(w, (QSplitter, QStackedWidget)):
        return [w.widget(i) for i in range(w.count())]
    if isinstance(w, QScrollArea):
        return [w.widget()] if w.widget() is not None else []
    if isinstance(w, QAbstractScrollArea):            # widgets placed in table cells
        w = w.viewport()
    elif isinstance(w, (QComboBox, QAbstractSpinBox, QLineEdit)):
        return []
    laid = list(_layout_widgets(w.layout())) if w.layout() is not None else []
    known = set(laid)
    return laid + [c for c in w.children() if isinstance(c, QWidget) and not c.isWindow() and c not in known]


def reading_order(page: QWidget) -> list[QWidget]:
    """The Tab stops of `page` in the order of its layouts (hidden and disabled ones included)."""
    out: list[QWidget] = []

    def walk(w: QWidget) -> None:
        if w.focusPolicy() & Qt.TabFocus:
            out.append(w)
        for c in _children(w):
            walk(c)
    walk(page)
    return out


def order_focus(page: QWidget) -> bool:
    """Puts the Tab order of `page` into reading order; False when it already was."""
    stops = reading_order(page)
    if len(stops) < 2:
        return False
    wanted, at, before = set(stops), [], None
    window = page.window()
    w = window.nextInFocusChain()
    while w is not None and w is not window:          # from the top of the window: a rotated order is wrong too
        if w in wanted:
            at.append(w)
        elif not at and w.focusPolicy() & Qt.TabFocus:
            before = w
        w = w.nextInFocusChain()
    if at == stops:
        return False
    if before is not None:
        stops = [before] + stops
    for a, b in zip(stops, stops[1:]):
        QWidget.setTabOrder(a, b)
    return True
