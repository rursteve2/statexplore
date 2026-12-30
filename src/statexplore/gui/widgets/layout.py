"""Layout helpers shared by the pages (v1.3.1 UI-32 / UI-33)."""
from __future__ import annotations

from PySide6.QtCore import QSize, Qt
from PySide6.QtWidgets import QComboBox, QScrollArea, QWidget

WINDOW_TITLE, WINDOW_FRAME = 32, 8     # logical px of a window's title bar and borders

# The whole-section scroll bar: wider, higher contrast, a large drag handle, distinct hover / pressed states.
# Set on the scroll area's OWN vertical bar, so tables and lists inside the section keep their normal bars.
SECTION_SCROLLBAR = """
QScrollBar:vertical { width: 16px; background: #e3e8ef; border-left: 1px solid #c5cfdb; margin: 0; }
QScrollBar::handle:vertical { background: #8796a8; min-height: 48px; border-radius: 5px; margin: 2px 3px; }
QScrollBar::handle:vertical:hover { background: #5d7290; }
QScrollBar::handle:vertical:pressed { background: #2b5d8c; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: none; }
"""


def section_scroll(widget: QWidget, min_width: int | None = None) -> QScrollArea:
    """A resizable scroll area for a page's configuration column, with the wide section scroll bar."""
    scroll = QScrollArea()
    scroll.setObjectName("sectionScroll")
    scroll.setWidget(widget)
    scroll.setWidgetResizable(True)
    scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
    bar = scroll.verticalScrollBar()
    bar.setObjectName("sectionScrollBar")
    bar.setStyleSheet(SECTION_SCROLLBAR)
    bar.setToolTip("Scrolls the whole settings section")
    if min_width:
        scroll.setMinimumWidth(min_width)
    make_responsive(widget)
    return scroll


class ResultScroll(QScrollArea):
    """A result pane that keeps its parts readable on a low window (v1.8.0 44C, 1920 x 1080 at 150 %): it scrolls
    vertically instead of squeezing its tables; on a normal window it looks and behaves as if it were not there. Its
    width need is the content's own, so a splitter cannot clip the controls."""

    def __init__(self, content: QWidget):
        super().__init__()
        self.setObjectName("resultScroll")
        self.setFrameShape(QScrollArea.NoFrame)
        self.setWidgetResizable(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setFocusPolicy(Qt.NoFocus)         # nothing of its own to operate; it follows the focus inside it
        self.setWidget(content)

    def minimumSizeHint(self) -> QSize:  # noqa: N802 - Qt API
        inner = self.widget().minimumSizeHint()
        bar = self.verticalScrollBar().sizeHint().width() if inner.height() > self.height() else 0
        return QSize(inner.width() + bar, min(inner.height(), 200))


def fit_window(win: QWidget) -> None:
    """A dialog never opens larger than the free area of its screen: its buttons would be outside (44C)."""
    screen = win.screen()
    if screen is None or win.isMaximized() or win.isFullScreen():
        return
    free = screen.availableGeometry().adjusted(WINDOW_FRAME, WINDOW_TITLE, -WINDOW_FRAME, -WINDOW_FRAME)
    size = win.size().boundedTo(free.size())
    if size == win.size():
        return
    win.resize(size)
    at = win.pos()
    win.move(max(free.left(), min(at.x(), free.right() - size.width())),
             max(free.top() - WINDOW_TITLE, min(at.y(), free.bottom() - size.height() - WINDOW_TITLE)))


def fit_pixmap(pix, width: int, height: int, ratio: float):
    """`pix` fitted into width x height logical px (never above 100 %), with the pixels the scaled screen really has:
    a picture scaled in logical pixels is blurred at 125 % and 150 % (44C)."""
    size = QSize(pix.width(), pix.height()).boundedTo(QSize(max(width, 1), max(height, 1)))
    out = pix.scaled(size * ratio, Qt.KeepAspectRatio, Qt.SmoothTransformation)
    out.setDevicePixelRatio(ratio)
    return out


def fit_combo(combo: QComboBox, min_chars: int = 14) -> QComboBox:
    """A dropdown that shrinks with its panel instead of clipping or pushing the layout (UI-33): the closed box
    shows at least `min_chars` characters, the open list is as wide as its longest entry, and every entry (and the
    box itself) carries its full text as a tooltip."""
    combo.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
    combo.setMinimumContentsLength(min_chars)

    def sync() -> None:
        fm = combo.view().fontMetrics()
        widest = 0
        for i in range(combo.count()):
            text = combo.itemText(i)
            if not combo.itemData(i, Qt.ToolTipRole):
                combo.setItemData(i, text, Qt.ToolTipRole)
            widest = max(widest, fm.horizontalAdvance(text))
        combo.view().setMinimumWidth(widest + 40)
        combo.setToolTip(combo.currentText())

    sync()
    model = combo.model()
    model.rowsInserted.connect(lambda *_: sync())
    model.modelReset.connect(sync)
    combo.currentIndexChanged.connect(lambda *_: combo.setToolTip(combo.currentText()))
    return combo


def make_responsive(widget: QWidget) -> None:
    """Width-aware settings (UI-33): every dropdown shrinks safely and shows its full text as a tooltip, long
    explanatory labels wrap instead of clipping, number fields keep the width of their longest value, and form rows put the
    field under its label when narrow."""
    from PySide6.QtWidgets import QAbstractSpinBox, QFormLayout, QLabel

    for combo in widget.findChildren(QComboBox):
        if not combo.property("sx_fit"):
            fit_combo(combo)
            combo.setProperty("sx_fit", True)
    for label in widget.findChildren(QLabel):
        if len(label.text()) > 60 and not label.wordWrap():
            label.setWordWrap(True)
    for spin in widget.findChildren(QAbstractSpinBox):
        # v1.8.1: a form row may squeeze a number field below its longest value; the need depends on style, font and scaling
        spin.ensurePolished()
        spin.setMinimumWidth(min(spin.maximumWidth(), max(spin.minimumWidth(), spin.minimumSizeHint().width())))
    for form in widget.findChildren(QFormLayout):
        form.setRowWrapPolicy(QFormLayout.WrapLongRows)
        form.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)


# ---- alpha.6 EXT-A5-05: responsive panels --------------------------------------------------------------------------

from PySide6.QtCore import QEvent, QObject, QPoint, QRect, QSize, QTimer  # noqa: E402
from PySide6.QtWidgets import QAbstractScrollArea, QLayout, QSplitter, QTextEdit  # noqa: E402

RESULT_MIN = 360            # logical px: a result pane is never squeezed below this by the splitter
RESULT_SHARE = 0.5          # automatic layouts give the result pane at least this share of the page width
SIDE_SCROLL_MIN = 300       # scrollable option panes may shrink to this (they scroll horizontally below it)


class FlowLayout(QLayout):
    """Lays widgets out left to right and wraps them onto further lines when the row is too narrow, so a row of action
    buttons never forces its panel (and the window) wider or clips a button (EXT-A5-05)."""

    def __init__(self, parent: QWidget | None = None, spacing: int = 6):
        super().__init__(parent)
        self._items: list = []
        self._spacing = spacing
        self.setContentsMargins(0, 0, 0, 0)

    def addItem(self, item) -> None:  # noqa: N802 - Qt API
        self._items.append(item)

    def count(self) -> int:
        return len(self._items)

    def itemAt(self, i: int):  # noqa: N802
        return self._items[i] if 0 <= i < len(self._items) else None

    def takeAt(self, i: int):  # noqa: N802
        return self._items.pop(i) if 0 <= i < len(self._items) else None

    def expandingDirections(self):  # noqa: N802
        return Qt.Orientations(0)

    def hasHeightForWidth(self) -> bool:  # noqa: N802
        return True

    def heightForWidth(self, width: int) -> int:  # noqa: N802
        return self._do_layout(QRect(0, 0, width, 0), apply=False)

    def setGeometry(self, rect: QRect) -> None:  # noqa: N802
        super().setGeometry(rect)
        self._do_layout(rect, apply=True)

    def sizeHint(self) -> QSize:  # noqa: N802
        w = h = 0
        for it in self._visible():
            s = it.sizeHint()
            w += s.width() + (self._spacing if w else 0)
            h = max(h, s.height())
        m = self.contentsMargins()
        return QSize(w + m.left() + m.right(), h + m.top() + m.bottom())

    def minimumSize(self) -> QSize:  # noqa: N802
        size = QSize()
        for it in self._visible():
            size = size.expandedTo(it.minimumSize())
        m = self.contentsMargins()
        return size + QSize(m.left() + m.right(), m.top() + m.bottom())

    def _visible(self) -> list:
        return [it for it in self._items if not (it.widget() is not None and it.widget().isHidden())]

    def _do_layout(self, rect: QRect, apply: bool) -> int:
        m = self.contentsMargins()
        r = rect.adjusted(m.left(), m.top(), -m.right(), -m.bottom())
        x, y, line_h = r.x(), r.y(), 0
        for it in self._visible():
            hint = it.sizeHint()
            if x > r.x() and x + hint.width() > r.right() + 1:
                x, y, line_h = r.x(), y + line_h + self._spacing, 0
            if apply:
                it.setGeometry(QRect(QPoint(x, y), QSize(min(hint.width(), max(r.width(), 1)), hint.height())))
            x += hint.width() + self._spacing
            line_h = max(line_h, hint.height())
        return y + line_h - rect.y() + m.bottom()


class PanelSplit(QObject):
    """Responsive behaviour for a page's main horizontal splitter (list / options panes beside one result pane):

    - the result pane is never collapsible and never narrower than `result_min`; the other panes are collapsible and
      scroll (a pane that did not scroll is put into a section scroll area), so they can be narrow without clipping;
    - while the user has not dragged a divider (automatic layout), every resize gives the list / options panes their
      preferred width (the page's own initial sizes) but never more than leaves the result pane `share` of the width:
      a smaller window shrinks the options, not the results;
    - `toggle_sides()` collapses / restores every list / options pane.
    Dragging a divider is always possible; after a drag the user's proportions are kept until `reset()`."""

    def __init__(self, split: QSplitter, result: int = -1, result_min: int = RESULT_MIN, share: float = RESULT_SHARE,
                 preferred: tuple[int, ...] = ()):
        super().__init__(split)
        self.split = split
        self.result = result % split.count()
        self.share = share
        self.result_min = result_min
        self.user_adjusted = False
        self._saved: list[int] | None = None
        self._pending = False
        self._laid_out = False
        self._collapse_pending = False
        self.preferred: dict[int, int] = {}
        split.setProperty("sx_panels", True)
        split.setChildrenCollapsible(True)
        for i in range(split.count()):
            split.setCollapsible(i, i != self.result)
            split.setStretchFactor(i, 1 if i == self.result else 0)
        res = split.widget(self.result)
        for combo in res.findChildren(QComboBox):      # dropdowns in the result pane shrink safely (full-text tips)
            if not combo.property("sx_fit"):
                fit_combo(combo)
                combo.setProperty("sx_fit", True)
        self._result_widget = res
        self._sync_result_min()
        res.installEventFilter(self)
        if isinstance(res, ResultScroll):
            res.widget().installEventFilter(self)      # the need of the scrolled content counts
            self._result_content = res.widget()
        else:
            self._result_content = res
        for i in self.sides():
            w = split.widget(i)
            k = len(self.preferred)
            self.preferred[i] = preferred[k] if k < len(preferred) else min(w.sizeHint().width(), 460)
            if not isinstance(w, QAbstractScrollArea):
                # a list / options pane that does not scroll is put in a section scroll area: on a small or scaled
                # screen it scrolls (both directions) instead of forcing the window larger or clipping controls
                scroll = section_scroll(w)          # takes `w` out of the splitter (ownership stays with Qt)
                split.insertWidget(i, scroll)
                split.setCollapsible(i, True)
                split.setStretchFactor(i, 0)
                w = scroll
            elif isinstance(w, QScrollArea) and w.widget() is not None:
                make_responsive(w.widget())
            if w.minimumWidth() > SIDE_SCROLL_MIN:
                w.setMinimumWidth(SIDE_SCROLL_MIN)      # it scrolls horizontally below this (no clipping)
        split.splitterMoved.connect(self._moved)
        split.installEventFilter(self)

    def sides(self) -> list[int]:
        return [i for i in range(self.split.count()) if i != self.result]

    def _moved(self, *_a) -> None:
        self.user_adjusted = True
        self._saved = None

    def _sync_result_min(self) -> None:
        """The result pane's minimum: `result_min`, or more when its own controls need more. Kept in step with its
        content, because an explicit minimum below the content's need would let the splitter clip controls."""
        res = self._result_widget
        need = max(self.result_min, res.minimumSizeHint().width())
        if res.minimumWidth() != need:
            res.setMinimumWidth(need)

    def eventFilter(self, obj, event) -> bool:  # noqa: N802
        if (obj is self._result_widget or obj is self._result_content) and event.type() == QEvent.LayoutRequest:
            self._sync_result_min()
            return False
        if obj is self.split and event.type() in (QEvent.Resize, QEvent.Show) and not self._pending:
            self._pending = True
            QTimer.singleShot(0, self.rebalance)
        return False

    def sides_collapsed(self) -> bool:
        sizes = self.split.sizes()
        return all(sizes[i] == 0 for i in self.sides())

    def _min_width(self, i: int) -> int:
        w = self.split.widget(i)            # what QSplitter itself honours: an explicit minimum, else the hint
        return w.minimumWidth() or w.minimumSizeHint().width()

    def auto_sizes(self, total: int, collapsed: set[int] = frozenset()) -> list[int]:
        """The automatic layout for a splitter `total` px wide (panes in `collapsed` stay at 0)."""
        n = self.split.count()
        sides = [i for i in self.sides() if i not in collapsed]
        keep = max(self.result_min, int(total * self.share))
        room = max(total - keep, 0)
        pref = {i: max(self.preferred.get(i, 0), self._min_width(i)) for i in sides}
        want = sum(pref.values())
        new = [0] * n
        if want > room and want > 0:
            mins = {i: self._min_width(i) for i in sides}
            extra = max(room - sum(mins.values()), 0)
            flex = sum(pref[i] - mins[i] for i in sides) or 1
            for i in sides:
                new[i] = mins[i] + int(extra * (pref[i] - mins[i]) / flex)
        else:
            for i in sides:
                new[i] = pref[i]
        new[self.result] = max(total - sum(new), 0)
        return new

    def rebalance(self) -> None:
        """Re-apply the automatic layout (only while the user has not dragged a divider)."""
        self._pending = False
        if not self.split.isVisible():
            return
        sizes = self.split.sizes()
        total = sum(sizes)
        if total <= 0:
            return
        if self._collapse_pending:          # collapse requested before the splitter was first laid out
            self._collapse_pending = False
            self._laid_out = True
            self.collapse_sides()
            return
        if self.user_adjusted:
            return
        # after the first automatic layout a pane at width 0 was collapsed on purpose and stays collapsed
        collapsed = {i for i in self.sides() if sizes[i] == 0} if self._laid_out else set()
        self._laid_out = True
        new = self.auto_sizes(total, collapsed)
        if new != sizes:
            self.split.setSizes(new)

    def toggle_sides(self) -> bool:
        """Collapse the list / options panes (True) or restore them (False)."""
        sizes = self.split.sizes()
        if not self.sides_collapsed():
            self._saved = sizes
            self._laid_out = True           # zero widths are now intentional (a later layout keeps them)
            new = [0] * len(sizes)
            new[self.result] = sum(sizes)
            self.split.setSizes(new)
            return True
        self.restore_sides()
        return False

    def collapse_sides(self) -> None:
        if sum(self.split.sizes()) <= 0 or not self.split.isVisible():
            self._collapse_pending = True       # applied by the first layout (a page that was never shown)
            return
        if not self.sides_collapsed():
            self.toggle_sides()

    def restore_sides(self) -> None:
        self._collapse_pending = False
        if not self.sides_collapsed():
            return
        total = sum(self.split.sizes())
        saved = self._saved
        self._saved = None
        if self.user_adjusted and saved and sum(saved) > 0:
            new = [int(s * total / sum(saved)) for s in saved]
            for i in self.sides():          # never restore a pane below its minimum (it would collapse again)
                new[i] = max(new[i], self._min_width(i))
            new[self.result] = max(total - sum(new[i] for i in self.sides()), 1)
        else:
            new = self.auto_sizes(total)
        self.split.setSizes(new)

    def reset(self) -> None:
        """Back to the automatic layout (the user's divider positions are forgotten; collapsed panes are shown)."""
        self.user_adjusted = False
        self._saved = None
        total = sum(self.split.sizes())
        if total > 0:
            self.split.setSizes(self.auto_sizes(total))


def main_splitter(page: QWidget) -> QSplitter | None:
    """A page's outermost horizontal splitter (not nested in another splitter), or None."""
    for s in page.findChildren(QSplitter):
        if s.orientation() != Qt.Horizontal:
            continue
        p = s.parentWidget()
        nested = False
        while p is not None and p is not page:
            if isinstance(p, QSplitter):
                nested = True
                break
            p = p.parentWidget()
        if not nested:
            return s
    return None


def wrap_words_only(widget: QWidget) -> None:
    """Rich-text result views wrap at word boundaries only: a narrow table cell scrolls horizontally instead of being
    broken character by character (EXT-A5-05)."""
    from PySide6.QtGui import QTextOption

    for te in widget.findChildren(QTextEdit):
        if te.isReadOnly() and te.lineWrapMode() == QTextEdit.WidgetWidth:
            te.setWordWrapMode(QTextOption.WordWrap)
            te.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
