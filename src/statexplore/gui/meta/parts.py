"""Small shared parts: panel base, labels, focus frame, wheel guard."""
from __future__ import annotations

from typing import Any

from PySide6.QtCore import QEvent, QObject, Qt
from PySide6.QtGui import QAccessible, QAccessibleEvent, QColor, QPainter, QPen
from PySide6.QtWidgets import QApplication, QComboBox, QFocusFrame, QLabel, QLineEdit, QWidget

STYLE = """
QLabel#metaHead { font-size: 14px; font-weight: 600; color: #12263f; padding-top: 4px; }
QLabel#metaBig { font-size: 18px; font-weight: 600; color: #12263f; padding: 4px 0; }
QLabel#guide { color: #3d4f63; }
QLabel#metaBox, QLabel#consequence { background: #eef4fb; color: #12263f; border: 1px solid #8fa9c4; padding: 6px; }
QLabel#metaStale { background: #fff4d6; color: #4a3500; border: 2px solid #8d6e00; padding: 6px; font-weight: 600; }
QLabel#metaCurrent { background: #e8f3e9; color: #12381a; border: 1px solid #3b7a45; padding: 6px; font-weight: 600; }
QLabel#metaRefused { color: #8a1212; font-weight: 600; }
QPushButton#step { padding: 6px 10px; border: 1px solid #8796a8; border-radius: 4px; background: #f6f8fb; color: #12263f;
                   text-align: left; }
QPushButton#step:checked { background: #1f4e7c; color: white; font-weight: 600; }
QPushButton#primary { padding: 7px 18px; border: 1px solid #12263f; border-radius: 4px; background: #1f4e7c; color: white;
                      font-weight: 600; }
QPushButton#primary:disabled { background: #e3e8ef; color: #55606d; border: 1px solid #8796a8; }
"""


def label(text: str = "", kind: str = "", name: str = "") -> QLabel:
    """A wrapping, selectable label. kind: guide | metaHead | metaBox ... (style and what the advanced view hides)."""
    w = QLabel(text)
    w.setTextFormat(Qt.PlainText)
    w.setWordWrap(True)
    w.setTextInteractionFlags(Qt.TextSelectableByMouse)
    if kind:
        w.setObjectName(kind)
    if name:
        w.setAccessibleName(name)
    return w


def status_label(name: str, kind: str = "metaBox") -> QLabel:
    """A label with a changing message that the keyboard can reach and a screen reader names."""
    w = label("", kind, name)
    w.setTextInteractionFlags(Qt.TextSelectableByMouse | Qt.TextSelectableByKeyboard)
    w.setFocusPolicy(Qt.StrongFocus)
    return w


def say(w: QLabel, text: str, announce: bool = False) -> None:
    """Show a message, or hide the label when there is none. `announce`: a screen reader says it; the focus stays."""
    new = text != w.text()
    w.setText(text)
    w.setAccessibleDescription(text)
    w.setVisible(bool(text))
    if announce and new and text:
        QAccessible.updateAccessibility(QAccessibleEvent(w, QAccessible.Event.Alert))


class _Wheel(QObject):
    """The wheel scrolls the page; it does not change a setting under the pointer that has no focus."""

    def eventFilter(self, w: QObject, e: QEvent) -> bool:  # noqa: N802
        if e.type() == QEvent.Wheel and isinstance(w, QWidget) and not w.hasFocus():
            e.ignore()
            return True
        return False


_WHEEL: _Wheel | None = None


def quiet(w: QWidget) -> Any:
    global _WHEEL
    if _WHEEL is None:
        _WHEEL = _Wheel(QApplication.instance())
    w.setFocusPolicy(Qt.StrongFocus)
    w.installEventFilter(_WHEEL)
    return w


def combo(name: str, items: Any = ()) -> QComboBox:
    c = quiet(QComboBox())
    c.setAccessibleName(name)
    c.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
    c.setMinimumContentsLength(12)
    for value, text in items:
        c.addItem(text, value)
    return c


def pick(c: QComboBox, value: Any) -> None:
    c.setCurrentIndex(c.findData(value))


def fill(w: QLineEdit, text: str) -> None:
    if w.text() != text:
        w.setText(text)


class FocusRing(QFocusFrame):
    """A clear ring around the control that has the keyboard focus, for every control of the page."""

    def __init__(self, page: QWidget):
        super().__init__(page)
        self.page = page
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        QApplication.instance().focusChanged.connect(self._moved)

    def _moved(self, _old: Any, new: Any) -> None:
        try:
            inside = isinstance(new, QWidget) and self.page.isAncestorOf(new)
            self.setWidget(new if inside else None)
            if not inside:
                self.hide()
        except RuntimeError:                     # the page is being closed
            pass

    def paintEvent(self, _e: Any) -> None:  # noqa: N802
        p = QPainter(self)
        p.setPen(QPen(QColor("#c04a00"), 2))
        p.drawRect(self.rect().adjusted(1, 1, -1, -1))
        p.end()


class Panel(QWidget):
    """A part of the page over the controller's synthesis. `load` shows the present state and never changes it."""

    def __init__(self, ctl: Any):
        super().__init__()
        self.ctl = ctl
        self.loading = False

    def refresh(self) -> None:
        self.loading = True
        try:
            self.load()
        finally:
            self.loading = False

    def load(self) -> None:
        raise NotImplementedError

    def flush(self) -> None:
        """Take over text that is typed but not confirmed by leaving the field."""

    def change(self, **kw: Any) -> None:
        """A change by the person. After a refusal the controls show the unchanged setting again."""
        if not self.loading and not self.ctl.change(**kw):
            self.refresh()
