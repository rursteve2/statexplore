"""Reusable accessibility audit for any page widget (v1.8.0 44D, MA-040). Offscreen Qt; no R, no project needed.

    from v180_a11y import assert_accessible, audit
    assert_accessible(page)                  # page: a page of an open MainWindow (its stack's current widget), or
    assert_accessible(prepare(page))         # a page on its own: gives it what the main window gives its pages first
Every tab of the page is visited. Fill the page first: an empty table has nothing to check.

Rules (id: what is reported)
  NAME      an interactive widget has no name for a screen reader (own name, own text, bound label, or the title of a
            group box that holds nothing else), or two fields of one kind in one section have the same name
  LABEL     a visible label stands directly before a field in the same row, but is not bound to it and does not agree
            with the field's name
  FOCUS     an interactive widget cannot be reached with the keyboard at all
  UNREACHED it accepts Tab, but walking the page with Tab never arrives there
  TRAP      Tab does not leave the widget
  ORDER     Tab goes backwards (to a control above, or left in the same row) inside one container
  RING      the picture of the widget does not change when it gets the keyboard focus
  TABLE     a table or tree has an unnamed column, hides its column headers, or a read-only text cannot be read and
            copied with the keyboard
  COLOR     a table cell carries a status color without a second sign (font, icon, or accessible text)
  CONTRAST  text below 4.5:1 against its background (disabled controls are exempt, as in WCAG 1.4.3)
What this cannot prove: what Narrator really says, the focus ring of the Windows style (default buttons are not judged
at all), high-contrast mode.
"""
from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass
from typing import Iterator

from PySide6.QtCore import QPoint, QRect, Qt
from PySide6.QtGui import QAccessible, QColor, QTextCursor, QTextDocument, QTextTable
from PySide6.QtGui import Qt as GuiQt     # mightBeRichText lives in QtGui
from PySide6.QtTest import QTest
from PySide6.QtWidgets import (
    QAbstractButton, QAbstractItemView, QAbstractScrollArea, QAbstractSlider, QAbstractSpinBox, QApplication, QBoxLayout,
    QCheckBox, QComboBox, QDialog, QFormLayout, QGraphicsView, QGroupBox, QHeaderView, QLabel, QLineEdit, QListView,
    QMainWindow, QPlainTextEdit, QPushButton, QRadioButton, QScrollBar, QTableView, QTabBar, QTabWidget, QTextEdit, QTreeView, QWidget,
)

MIN_CONTRAST = 4.5
LINKS_MOST = 400
JOINING = {"vs", "to", "and", "of", "by", "–", "-"}        # words between two fields, not labels
FIELDS = (QComboBox, QLineEdit, QAbstractSpinBox, QTextEdit, QPlainTextEdit, QAbstractItemView, QAbstractSlider)
INTERACTIVE = FIELDS + (QAbstractButton, QTabBar, QGraphicsView)


@dataclass(frozen=True)
class Finding:
    rule: str
    where: str
    detail: str

    def __str__(self) -> str:
        return f"{self.rule:9} {self.where}: {self.detail}"


# ---- which widgets --------------------------------------------------------------------------------------------------

def internal(w: QWidget) -> bool:
    """A part of another control (a combo box's edit line, a header, a scroll bar), not a control of its own."""
    if isinstance(w, (QScrollBar, QHeaderView)) or w.objectName().startswith("qt_"):
        return True
    p = w.parentWidget()
    while p is not None and not p.isWindow():
        if isinstance(p, (QComboBox, QAbstractSpinBox)):
            return True
        if isinstance(p, QTabBar) or (isinstance(p, QAbstractItemView) and w.parentWidget() is p):
            return True                       # a tab's close button; a table's corner or its frozen first column
        p = p.parentWidget()
    return type(w).__name__ in ("QTableCornerButton",) or (type(w) is QAbstractButton)


def interactive(root: QWidget) -> list[QWidget]:
    own = [root] if isinstance(root, INTERACTIVE) else []
    return [w for w in own + root.findChildren(QWidget)
            if isinstance(w, INTERACTIVE) and w.isVisible() and not internal(w) and not w.isWindow()
            and not (isinstance(w, QTabBar) and w.count() < 2)]


def views(root: QWidget) -> Iterator[str]:
    """Shows every tab of every tab widget of `root` in turn (nested ones too); yields a name for each state."""
    app = QApplication.instance()
    app.processEvents()
    yield ""
    seen: set[int] = set()

    def walk(prefix: str) -> Iterator[str]:
        for t in root.findChildren(QTabWidget):
            if id(t) in seen or not t.isVisible():
                continue
            seen.add(id(t))
            first = t.currentIndex()
            for i in range(t.count()):
                if i == first or not t.isTabEnabled(i) or not t.isTabVisible(i):
                    continue
                t.setCurrentIndex(i)
                app.processEvents()
                app.processEvents()
                name = f"{prefix}[{t.tabText(i)}]"
                yield name
                yield from walk(name)
            t.setCurrentIndex(first)
            app.processEvents()
    yield from walk("")


def where(w: QWidget, root: QWidget) -> str:
    """A short stable path: named ancestors and the widget itself."""
    label = w.accessibleName() or w.objectName() or (w.text() if isinstance(w, (QAbstractButton, QLabel)) else "")
    attr, p = "", w.parentWidget()
    owner = w
    while owner is not None and not attr:            # the attribute name on the nearest owner makes it findable
        owner = owner.parentWidget()
        if owner is None:
            break
        attr = next((f"{type(owner).__name__}.{k}" for k, v in vars(owner).items() if v is w), "")
    group = ""
    while p is not None and p is not root:
        if isinstance(p, QGroupBox) and p.title():
            group = f"({p.title()}) "
            break
        p = p.parentWidget()
    return f"{group}{type(w).__name__} {attr or ''} {plain(label)[:50]!r}".replace("  ", " ")


# ---- names ----------------------------------------------------------------------------------------------------------

def plain(text: str) -> str:
    if GuiQt.mightBeRichText(text):
        doc = QTextDocument()
        doc.setHtml(text)
        text = doc.toPlainText()
    return re.sub(r"\s+", " ", text.replace("&&", "\0").replace("&", "").replace("\0", "&")).strip()


def buddies(w: QWidget) -> list[QLabel]:
    return [lab for lab in w.window().findChildren(QLabel) if lab.buddy() is w]


def name_of(w: QWidget) -> str:
    """The name a screen reader is given. Qt's group-title fallback counts only when the group holds one control."""
    if w.accessibleName():
        return plain(w.accessibleName())
    for lab in buddies(w):
        if plain(lab.text()):
            return plain(lab.text())
    if isinstance(w, QAbstractButton) and plain(w.text()):
        return plain(w.text())
    if isinstance(w, QTabBar):
        return " / ".join(w.tabText(i) for i in range(w.count()))
    p = w.parentWidget()
    if isinstance(p, QGroupBox) and len(interactive(p)) == 1:
        return plain(p.title())
    if isinstance(w, (QLineEdit, QAbstractButton)):   # the placeholder / tool-tip fallback Qt itself offers
        iface = QAccessible.queryAccessibleInterface(w)
        if iface is not None:
            t = plain(iface.text(QAccessible.Text.Name))
            return "" if isinstance(p, QGroupBox) and t == plain(p.title()) else t
    return ""


def meaningful(name: str) -> bool:
    return bool(re.search(r"[^\W_]", name))


def label_before(w: QWidget) -> QLabel | None:
    """The visible label directly before `w` in the same form row or horizontal row."""
    p = w.parentWidget()
    root = p.layout() if p is not None else None

    def search(lay):
        i = lay.indexOf(w)
        if i >= 0:
            if isinstance(lay, QFormLayout):
                lab = lay.labelForField(w)
                return lab
            if isinstance(lay, QBoxLayout) and lay.direction() == QBoxLayout.LeftToRight and i > 0:
                return lay.itemAt(i - 1).widget()
            return None
        for k in range(lay.count()):
            sub = lay.itemAt(k).layout()
            if sub is not None:
                hit = search(sub)
                if hit is not None:
                    return hit
        return None

    lab = search(root) if root is not None else None
    return lab if isinstance(lab, QLabel) and lab.isVisible() and len(plain(lab.text())) <= 60 else None


def name_findings(root: QWidget) -> list[Finding]:
    out = []
    taken: dict[tuple, QWidget] = {}
    for w in interactive(root):
        name = name_of(w)
        if not meaningful(name):
            out.append(Finding("NAME", where(w, root), "no accessible name"))
            continue
        if isinstance(w, FIELDS):
            key = (name.lower(), id(_pane(w, root)), type(w).__name__)
            if key in taken and w.isEnabled():
                out.append(Finding("NAME", where(w, root), f"another field beside it has the same name {name!r}"))
            taken.setdefault(key, w)
            lab = label_before(w)
            if lab is not None and plain(lab.text()).lower() not in JOINING and lab.focusPolicy() == Qt.NoFocus and meaningful(plain(lab.text())):
                words = set(re.findall(r"\w+", plain(lab.text()).lower()))
                if lab.buddy() is None and not words & set(re.findall(r"\w+", name.lower())):
                    out.append(Finding("LABEL", where(w, root), f"label {plain(lab.text())!r} is not bound to it"))
    for w in root.findChildren(QWidget):          # pictures the program paints itself
        cls = type(w)
        if cls.__module__.startswith("statexplore") and "paintEvent" in vars(cls) and w.isVisible() and not name_of(w):
            out.append(Finding("NAME", where(w, root), "a painted picture without an accessible name"))
    return out


# ---- keyboard -------------------------------------------------------------------------------------------------------

def focusable(w: QWidget) -> bool:
    return bool(w.focusPolicy() & Qt.TabFocus == Qt.TabFocus) and w.isEnabled() and w.isVisible()


def _radio_covered(w: QWidget) -> bool:
    """Of an exclusive group only the checked button takes Tab; the arrow keys reach the others."""
    if not isinstance(w, QAbstractButton):
        return False
    g = w.group()
    if g is not None and g.exclusive():
        return any(focusable(b) for b in g.buttons())
    if isinstance(w, QRadioButton) and w.parentWidget() is not None:
        return any(focusable(b) for b in w.parentWidget().findChildren(QRadioButton))
    return False


def tab_walk(root: QWidget, limit: int = 1500) -> tuple[list[QWidget], list[QWidget]]:
    """Presses Tab from control to control through the window. Returns (visited widgets of root, traps)."""
    app = QApplication.instance()
    win = root.window()
    win.activateWindow()
    app.processEvents()
    starts = [w for w in interactive(root) if focusable(w)]
    if not starts:
        return [], []
    visited: list[QWidget] = []
    traps: list[QWidget] = []
    w = starts[0]
    w.setFocus(Qt.TabFocusReason)
    for key in (Qt.Key_Tab, Qt.Key_Backtab):  # the main window puts the order right at the first Tab
        QTest.keyClick(app.focusWidget() or w, key)
    first_in = win.nextInFocusChain()         # where Tab enters the page: from the top of the window
    while first_in is not None and first_in is not win:
        if focusable(first_in) and (first_in is root or root.isAncestorOf(first_in)):
            w = first_in
            break
        first_in = first_in.nextInFocusChain()
    w.setFocus(Qt.TabFocusReason)
    first = app.focusWidget()
    for _ in range(limit):
        cur = app.focusWidget()
        if cur is None:
            break
        if (cur is root or root.isAncestorOf(cur)) and cur not in visited:
            visited.append(cur)
        # a table moves its current cell with Tab when tabKeyNavigation is on: put it on a cell, as a user would be
        if isinstance(cur, QAbstractItemView) and cur.model() is not None and cur.model().rowCount() > 1 \
                and cur.tabKeyNavigation():
            nxt = None
        else:
            QTest.keyClick(cur, Qt.Key_Tab)
            nxt = app.focusWidget()
            if nxt is cur and isinstance(cur, QTextEdit) and cur.isReadOnly():      # Tab visits the links first
                for _link in range(LINKS_MOST):
                    QTest.keyClick(cur, Qt.Key_Tab)
                    nxt = app.focusWidget()
                    if nxt is not cur:
                        break
        if nxt is cur or nxt is None:
            traps.append(cur)
            _undo_tab(cur)
            nxt = cur.nextInFocusChain()
            for _n in range(5000):
                if focusable(nxt) and not (cur.isAncestorOf(nxt)):
                    break
                nxt = nxt.nextInFocusChain()
            if nxt is cur:
                break
            nxt.setFocus(Qt.TabFocusReason)
            nxt = app.focusWidget()
        if nxt is first:
            break
    return visited, traps


def _undo_tab(w: QWidget) -> None:
    if isinstance(w, (QTextEdit, QPlainTextEdit)) and not w.isReadOnly():
        w.undo()


def _rect(w: QWidget, ref: QWidget) -> QRect:
    return QRect(w.mapTo(ref, QPoint(0, 0)), w.size())


def _pane(w: QWidget, root: QWidget) -> QWidget:
    """The container whose reading order counts for `w`: the nearest group box or scroll area, else the page."""
    p = w.parentWidget()
    while p is not None and p is not root:
        if isinstance(p, (QGroupBox, QAbstractScrollArea)):
            return p
        p = p.parentWidget()
    return root


def keyboard_findings(root: QWidget) -> list[Finding]:
    out = []
    visited, traps = tab_walk(root)
    for w in interactive(root):
        if not w.isEnabled():
            continue
        if not focusable(w):
            if not _radio_covered(w) and not isinstance(w, QTabBar):
                out.append(Finding("FOCUS", where(w, root), "cannot take the keyboard focus"))
        elif w not in visited and not _radio_covered(w):
            out.append(Finding("UNREACHED", where(w, root), "never reached with Tab"))
    for w in traps:
        if (w is root or root.isAncestorOf(w)):
            out.append(Finding("TRAP", where(w, root), "Tab does not leave it"))
    for w in root.findChildren(QWidget):          # own widgets that react to the mouse only
        cls = type(w)
        if cls.__module__.startswith("statexplore") and w.isVisible() and w.isEnabled() and "mousePressEvent" in vars(cls) \
                and not focusable(w):
            out.append(Finding("FOCUS", where(w, root), "reacts to the mouse but cannot take the keyboard focus"))
    for a, b in zip(visited, visited[1:]):
        pane = _pane(a, root)
        if pane is not _pane(b, root) or a.isAncestorOf(b) or b.isAncestorOf(a):
            continue
        ra, rb = _rect(a, root), _rect(b, root)
        over_x = min(ra.right(), rb.right()) - max(ra.left(), rb.left())
        over_y = min(ra.bottom(), rb.bottom()) - max(ra.top(), rb.top())
        above = rb.bottom() <= ra.top() and over_x > 0
        left = rb.right() <= ra.left() and over_y > min(ra.height(), rb.height()) // 2
        if above or left:
            out.append(Finding("ORDER", where(b, root), f"comes after {where(a, root)} but stands "
                                                        f"{'above' if above else 'left of'} it"))
    return out


def focus_ring_findings(root: QWidget) -> list[Finding]:
    app = QApplication.instance()
    win = root.window()
    win.activateWindow()
    park = QWidget(win)                       # somewhere for the focus to be while the control is unfocused
    park.setFocusPolicy(Qt.StrongFocus)
    park.setGeometry(0, 0, 1, 1)
    park.show()
    seen: set[tuple] = set()
    out = []
    try:
        for w in interactive(root):
            if not focusable(w) or (isinstance(w, QPushButton) and w.isDefault()):
                continue                      # (the offscreen style draws a default button like a focused one)
            key = (type(w).__name__, w.objectName(), w.styleSheet(), isinstance(w, QCheckBox) and bool(w.text()),
                   isinstance(w, QAbstractItemView) and w.model() is not None and w.model().rowCount() > 0,
                   isinstance(w, (QTextEdit, QPlainTextEdit)) and w.isReadOnly())
            if key in seen:                   # the same kind of control is drawn the same way
                continue
            seen.add(key)
            park.setFocus()
            app.processEvents()
            plain_img = w.grab().toImage()
            w.setFocus(Qt.TabFocusReason)
            if not w.hasFocus():
                continue
            app.processEvents()
            win.setAttribute(Qt.WA_KeyboardFocusChange)      # what Qt sets when Tab is pressed: the ring is drawn
            if w.grab().toImage() == plain_img:
                out.append(Finding("RING", where(w, root), "looks the same with and without the keyboard focus"))
    finally:
        park.setParent(None)
        park.deleteLater()
    return out


def columns(w: QAbstractItemView, most: int = 40) -> int:
    return 1 if isinstance(w, QListView) else min(w.model().columnCount(), most)


# ---- tables and result texts ------------------------------------------------------------------------------------------

def table_findings(root: QWidget) -> list[Finding]:
    out = []
    for w in interactive(root):
        if isinstance(w, (QTableView, QTreeView)):
            m = w.model()
            if m is None or m.columnCount() == 0:
                continue
            head = w.horizontalHeader() if isinstance(w, QTableView) else w.header()
            if m.columnCount() > 1:
                if head.isHidden():
                    out.append(Finding("TABLE", where(w, root), "the column headers are hidden"))
                bad = [c for c in range(min(m.columnCount(), 200)) if not w.isColumnHidden(c)
                       and not str(m.headerData(c, Qt.Horizontal, Qt.DisplayRole) or "").strip()
                       and not str(m.headerData(c, Qt.Horizontal, Qt.AccessibleTextRole) or "").strip()]
                if bad:
                    out.append(Finding("TABLE", where(w, root), f"columns without a header: {bad}"))
        elif isinstance(w, (QTextEdit, QPlainTextEdit)) and w.isReadOnly():
            if not w.textInteractionFlags() & Qt.TextSelectableByKeyboard:
                out.append(Finding("TABLE", where(w, root), "read-only text without keyboard selection and copy"))
        if isinstance(w, (QTableView, QTreeView, QListView)) and w.model() is not None:
            m, hit = w.model(), None
            for r in range(min(m.rowCount(), 60)):
                for c in range(columns(w)):
                    i = m.index(r, c)
                    colored = m.data(i, Qt.ForegroundRole) is not None or m.data(i, Qt.BackgroundRole) is not None
                    if colored and hit is None and not any(m.data(i, role) is not None for role in (
                            Qt.FontRole, Qt.DecorationRole, Qt.AccessibleTextRole, Qt.AccessibleDescriptionRole)):
                        hit = (r, c)
            if hit:
                out.append(Finding("COLOR", where(w, root), f"cell {hit}: color is the only sign"))
    return out


# ---- contrast -------------------------------------------------------------------------------------------------------------

def luminance(c: QColor) -> float:
    def ch(v: float) -> float:
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    return 0.2126 * ch(c.redF()) + 0.7152 * ch(c.greenF()) + 0.0722 * ch(c.blueF())


def contrast(a: QColor, b: QColor) -> float:
    x, y = sorted((luminance(a), luminance(b)), reverse=True)
    return (x + 0.05) / (y + 0.05)


def over(top: QColor, base: QColor) -> QColor:
    a = top.alphaF()
    return QColor.fromRgbF(*(top_c * a + base_c * (1 - a) for top_c, base_c in zip(
        (top.redF(), top.greenF(), top.blueF()), (base.redF(), base.greenF(), base.blueF()))))


def _background(w: QWidget) -> QColor:
    """The color most of the widget is really painted with."""
    img = w.grab().toImage()
    step = max(1, img.width() // 60), max(1, img.height() // 20)
    pix = Counter(img.pixel(x, y) for x in range(0, img.width(), step[0]) for y in range(0, img.height(), step[1]))
    if not pix:
        return w.palette().color(w.backgroundRole())
    c = QColor(pix.most_common(1)[0][0])
    if w.windowOpacity() and not img.hasAlphaChannel():
        return c
    a = QColor.fromRgba(pix.most_common(1)[0][0])
    return c if a.alpha() == 255 else over(a, w.window().palette().window().color())


def document_colors(doc: QTextDocument, fg: QColor, bg: QColor) -> Iterator[tuple[str, QColor, QColor]]:
    """(text, foreground, background) of every fragment of a rich text (span, paragraph and table cell backgrounds)."""
    block = doc.begin()
    while block.isValid():
        base = bg
        cur = doc.rootFrame()
        inner = None
        c = block.position()
        cursor = QTextCursor(block)
        table = cursor.currentTable()
        if isinstance(table, QTextTable):
            inner = table.cellAt(c).format().background()
            if inner.style() == Qt.NoBrush:
                inner = table.format().background()
        elif cursor.currentFrame() is not None and cursor.currentFrame() is not cur:
            inner = cursor.currentFrame().frameFormat().background()
        if inner is not None and inner.style() != Qt.NoBrush:
            base = over(inner.color(), base)
        b = block.blockFormat().background()
        if b.style() != Qt.NoBrush:
            base = over(b.color(), base)
        it = block.begin()
        while not it.atEnd():
            frag = it.fragment()
            if frag.isValid() and frag.text().strip():
                f = frag.charFormat()
                back = over(f.background().color(), base) if f.background().style() != Qt.NoBrush else base
                front = f.foreground().color() if f.foreground().style() != Qt.NoBrush else fg
                yield frag.text().strip(), front, back
            it += 1
        block = block.next()


def contrast_findings(root: QWidget) -> list[Finding]:
    out = []

    def check(w: QWidget, text: str, fg: QColor, bg: QColor) -> None:
        r = contrast(over(fg, bg), bg)
        if r < MIN_CONTRAST:
            out.append(Finding("CONTRAST", where(w, root),
                               f"{r:.2f}:1, {fg.name()} on {bg.name()}: {text[:40]!r}"))
    for w in [root] + root.findChildren(QWidget):
        if not w.isVisible() or not w.isEnabled() or w.width() < 2 or w.height() < 2:
            continue
        if isinstance(w, QLabel) and w.text():
            bg, fg = _background(w), w.palette().color(w.foregroundRole())
            if w.textFormat() == Qt.RichText or (w.textFormat() == Qt.AutoText and GuiQt.mightBeRichText(w.text())):
                doc = QTextDocument()
                doc.setHtml(w.text())
                for text, f, b in document_colors(doc, fg, bg):
                    check(w, text, f, b)
            else:
                check(w, w.text(), fg, bg)
        elif isinstance(w, QTextEdit):
            bg = _background(w.viewport())
            for text, f, b in document_colors(w.document(), w.palette().text().color(), bg):
                check(w, text, f, b)
        elif isinstance(w, QAbstractButton) and w.text() and not internal(w):
            role = w.palette().ColorRole.ButtonText if type(w).__name__ in ("QPushButton", "QToolButton") \
                else w.palette().ColorRole.WindowText
            sheet = "background" in w.styleSheet()        # else the style paints it from the palette
            check(w, w.text(), w.palette().color(role), _background(w) if sheet or role == w.palette().ColorRole.WindowText
                  else w.palette().button().color())
        elif isinstance(w, QAbstractItemView) and w.model() is not None and not internal(w):
            m, base = w.model(), w.palette().base().color()
            for r in range(min(m.rowCount(), 60)):
                for c in range(columns(w)):
                    i = m.index(r, c)
                    if not m.flags(i) & Qt.ItemIsEnabled:
                        continue
                    f, b = m.data(i, Qt.ForegroundRole), m.data(i, Qt.BackgroundRole)
                    text = str(m.data(i, Qt.DisplayRole) or "")
                    if (f is None and b is None) or not text:
                        continue
                    f = getattr(f, "color", lambda f=f: QColor(f))() if f is not None else w.palette().text().color()
                    b = getattr(b, "color", lambda b=b: QColor(b))() if b is not None else base
                    check(w, text, f, over(b, base))
    return out


# ---- the audit ---------------------------------------------------------------------------------------------------------------

RULES = (name_findings, keyboard_findings, focus_ring_findings, table_findings, contrast_findings)


def prepare(page: QWidget) -> QWidget:
    """A page without the main window gets the main window's keyboard defaults, focus frame and Tab order."""
    from statexplore.gui.widgets import a11y, precision

    precision.install(QApplication.instance())
    page.setStyleSheet(page.styleSheet() + a11y.FOCUS_STYLE)
    page.show()
    QApplication.processEvents()
    a11y.order_focus(page)
    return page


def audit(page: QWidget, rules=RULES, tabs: bool = True) -> list[Finding]:
    """Every finding of `page`, each once. The page is shown (offscreen) when it is not visible yet."""
    app = QApplication.instance()
    if not page.isVisible():
        win = page.window()
        if isinstance(win, (QMainWindow, QDialog)) or page.isWindow():
            win.show()
        app.processEvents()
    found: dict[Finding, None] = {}
    for _state in (views(page) if tabs else iter([""])):
        for rule in rules:
            for f in rule(page):
                found.setdefault(f)
    return list(found)


def assert_accessible(page: QWidget, **kw) -> None:
    found = audit(page, **kw)
    assert not found, f"{len(found)} accessibility findings:\n" + "\n".join(map(str, found))
