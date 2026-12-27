"""One plot tab: the drawn page, its studies as a table, and the same selection in both by mouse and by keyboard."""
from __future__ import annotations

from typing import Any

from PySide6.QtCore import QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QPen, QPixmap
from PySide6.QtWidgets import QPushButton, QSplitter, QTableView, QVBoxLayout, QWidget

from ...core.schema import Table
from ..models import table_to_frame
from ..widgets.layout import FlowLayout
from ..widgets.plot_preview import ZOOM_STEP, PlotView
from . import adapters as A
from .parts import combo, label, say, status_label
from .tables import NamedFrameModel, fit_columns, setup_table

DPI = (30.0, 400.0)         # limits of the resolution of one drawn page


def fit_dpi(mode: str, free: float, room: tuple[int, int], page: tuple[float, float]) -> float:
    """Dots per inch at which a page (inches) fits the room, in the units of the window."""
    dpi = free if mode == "free" else room[0] / page[0] if mode == "wide" else min(room[0] / page[0], room[1] / page[1])
    return min(DPI[1], max(DPI[0], dpi))


class StudyPlot(PlotView):
    """The picture of one page. Up / Down move through the studies, Enter opens the selected one, Esc clears the selection."""
    moved = Signal(int)
    turned = Signal(int)
    pointed = Signal(float, float)
    opened = Signal()
    cleared = Signal()

    rescaled = Signal()

    def __init__(self, name: str):
        super().__init__(name)
        self.mark: Any = None
        self.mode = "wide"                       # wide: as wide as the view | page: the whole page | free: zoomed
        self.free = 100.0                        # dpi of "free"
        self.page = (8.5, 11.0)                  # inches
        self.chosen = False                      # a study is selected, perhaps on another page

    # ---- size: the page is drawn anew for the size it is shown in, so its texts are never scaled down ----------------------
    def wanted(self) -> float:
        """Dots per inch at which the page fits the present view (in the units of the window)."""
        return fit_dpi(self.mode, self.free, self.room(), self.page)

    def room(self) -> tuple[int, int]:
        return max(1, self.width() - self.verticalScrollBar().sizeHint().width() - 6), max(1, self.height() - 6)

    def size_shown(self) -> tuple[float, float]:
        r = self._item.boundingRect()
        return r.width(), r.height()

    def fit(self) -> None:
        """Until the new drawing arrives, the present one is scaled."""
        if not self.has_image():
            return
        z = self.wanted() * self.page[0] / self.size_shown()[0]
        self.resetTransform()
        self.zoom = 1.0
        if abs(z - 1) > 0.004:
            self.scale(z, z)
            self.zoom = z
            self.rescaled.emit()

    def fit_to(self, mode: str) -> None:
        self.mode = mode
        self.fit()
        self.verticalScrollBar().setValue(self.verticalScrollBar().minimum())

    def _by(self, f: float) -> None:
        self.free, self.mode = min(DPI[1], max(DPI[0], self.wanted() * f)), "free"
        self.fit()

    def zoom_in(self) -> None:
        self._by(ZOOM_STEP)

    def zoom_out(self) -> None:
        self._by(1 / ZOOM_STEP)

    def resizeEvent(self, e: Any) -> None:  # noqa: N802
        super().resizeEvent(e)
        self.fit()

    def set_page(self, pix: QPixmap, page: tuple[float, float], keep: bool) -> None:
        """Show a drawing of a page of this size; `keep`: the same page as before, at the same place."""
        bar = self.verticalScrollBar()
        at = bar.value() / bar.maximum() if keep and bar.maximum() else 0.0
        self.mark, self.page = None, page        # the scene deletes its items
        super().set_image(pix)
        bar.setValue(round(at * bar.maximum()))

    def set_mark(self, box: tuple[float, float, float, float] | None, reveal: bool = True) -> None:
        """Frame one study; `box` as fractions of the page from the top left."""
        if self.mark is not None:
            self.scene().removeItem(self.mark)
            self.mark = None
        if box is not None and self.has_image():
            w, h = self.size_shown()
            pen = QPen(QColor("#c04a00"), 3)
            pen.setCosmetic(True)
            r = QRectF(box[0] * w, box[1] * h, (box[2] - box[0]) * w, (box[3] - box[1]) * h).adjusted(-3, -3, 3, 3)
            self.mark = self.scene().addRect(r, pen)
            if reveal:
                self.ensureVisible(self.mark, 20, 20)

    def clear(self) -> None:
        self.mark = None
        super().clear()

    def keyPressEvent(self, e: Any) -> None:  # noqa: N802
        k = e.key()
        if k in (Qt.Key_Up, Qt.Key_Down):
            self.moved.emit(1 if k == Qt.Key_Down else -1)
        elif k in (Qt.Key_PageUp, Qt.Key_PageDown):
            self.turned.emit(1 if k == Qt.Key_PageDown else -1)
        elif k in (Qt.Key_Return, Qt.Key_Enter):
            self.opened.emit()
        elif k == Qt.Key_Escape and self.chosen:
            self.cleared.emit()
        elif k == Qt.Key_0:
            self.fit_to("wide")
        else:
            super().keyPressEvent(e)

    def mouseReleaseEvent(self, e: Any) -> None:  # noqa: N802
        super().mouseReleaseEvent(e)
        px = self.image_pixel(e.position().toPoint()) if e.button() == Qt.LeftButton else None
        if px:
            w, h = self.size_shown()
            self.pointed.emit(px[0] / w, px[1] / h)


class PlotTab(QWidget):
    """Drawn when it is first looked at, in the background; only the last request is shown. Selecting a study never removes
    it."""
    study_opened = Signal(int)

    def __init__(self, kind: str, state: Any):
        super().__init__()
        self.kind, self.state = kind, state
        self.request, self.waiting = 0, False
        self.drawn: tuple[int, float] | None = None
        self.contract: dict[str, Any] | None = None
        self.stale: tuple[str, ...] = ()
        self.plot: Any = None
        self.done, self.page, self.row = False, 0, None
        lay = QVBoxLayout(self)
        holder = QWidget()
        bar = FlowLayout(holder)
        self.view = StudyPlot(A.PLOTS[kind])
        self.view.lookup = self._tip
        self.buttons: dict[str, QPushButton] = {}
        for key, text, fn in (("in", "Larger", self.view.zoom_in), ("out", "Smaller", self.view.zoom_out),
                              ("wide", "Page width", lambda: self.view.fit_to("wide")),
                              ("fit", "Whole page", lambda: self.view.fit_to("page")), ("prev", "Previous page", lambda: self.turn(-1)),
                              ("next", "Next page", lambda: self.turn(1))):
            b = QPushButton(text)
            b.clicked.connect(lambda _c=False, f=fn: f())
            bar.addWidget(b)
            self.buttons[key] = b
        self.where = label("", "", "Page of the plot")
        self.where.setWordWrap(False)
        self.where.setMinimumHeight(self.buttons["in"].sizeHint().height())
        bar.addWidget(self.where)
        self.sort = combo("Order of the studies", (("entered", "As entered"), ("effect", "By effect"), ("weight", "By weight"),
                                                   ("label", "By name")))
        self.sort.activated.connect(lambda _i: self._again())
        self.sort_head = label("Order")
        self.sort_head.setWordWrap(False)
        self.sort_head.setBuddy(self.sort)
        for w in (self.sort_head, self.sort):
            w.setMinimumHeight(self.sort.sizeHint().height())
            w.setVisible(kind in ("forest", "leave_one_out"))
            bar.addWidget(w)
        lay.addWidget(holder)
        self.note = status_label("Note on the plot")
        lay.addWidget(self.note)
        self.split = QSplitter(Qt.Horizontal)
        self.split.addWidget(self.view)
        self.table = setup_table(QTableView(), f"{A.PLOTS[kind]} as a table")
        self.model = NamedFrameModel()
        self.model.setParent(self)
        self.table.setModel(self.model)
        self.table.selectionModel().currentRowChanged.connect(self._from_table)
        self.table.doubleClicked.connect(lambda _i: self._open())
        self.split.addWidget(self.table)
        self.split.setSizes([700, 420])
        lay.addWidget(self.split, 1)
        self.selected = status_label("Selected study")
        lay.addWidget(self.selected)
        self.again = QTimer(self)                # the size changed: draw once when it has settled
        self.again.setSingleShot(True)
        self.again.setInterval(180)
        self.again.timeout.connect(self._redraw)
        self.view.rescaled.connect(self.again.start)
        self.view.moved.connect(self.step)
        self.view.turned.connect(self.turn)
        self.view.pointed.connect(self._point)
        self.view.opened.connect(self._open)
        self.view.cleared.connect(lambda: self.select(None))

    # ---- content ---------------------------------------------------------------------------------------------------------
    def set_contract(self, c: dict[str, Any] | None, stale: tuple[str, ...] = ()) -> None:
        self.contract, self.stale, self.row = c, stale, None
        self._again()

    def _again(self) -> None:
        self.done = False
        self.request += 1                        # an answer on its way is not wanted any more
        if self.isVisible():
            self.draw()

    def showEvent(self, e: Any) -> None:  # noqa: N802
        super().showEvent(e)
        self.draw()

    def draw(self) -> None:
        if self.done:
            return
        self.done, self.page, self.plot, self.drawn = True, 0, None, None
        self._update()
        if self.contract is None:
            say(self.note, "There are no studies to draw.")
            return
        options: dict[str, Any] = {"stale_reasons": self.stale}
        if self.kind in ("forest", "leave_one_out"):
            options["sort"] = self.sort.currentData()
        contract, kind = self.contract, self.kind

        v = self.view
        dpr, mode, free, room = v.devicePixelRatioF(), v.mode, v.free, v.room()

        def work() -> Any:
            plot, why = A.plot(kind, contract, options)
            if plot is None:
                return None, why, b""
            return plot, why, plot.render("png", 0, fit_dpi(mode, free, room, plot.sizes[0]) * dpr)

        say(self.note, "Drawing…")
        self._ask(work)

    def _ask(self, work: Any, keep: bool = False) -> None:
        """Draw in the background. `work` gives (plot, note, picture)."""
        self.request += 1
        no, self.waiting = self.request, True
        self.again.stop()

        def done(out: Any) -> None:
            if no == self.request:
                self.waiting = False
                self._show(*out, keep)

        def failed(msg: str) -> None:
            if no == self.request:
                self.waiting = False
                say(self.note, f"This page could not be drawn: {msg}. The numbers are in the tables.", announce=True)

        self.state.run_io(work, done, failed)

    def _show(self, plot: Any, why: str, png: bytes, keep: bool) -> None:
        new, self.plot = plot is not self.plot, plot
        say(self.note, why)
        if new:
            self._update()
        if plot is None:
            return
        pix = QPixmap()
        pix.loadFromData(png)
        pix.setDevicePixelRatio(self.view.devicePixelRatioF())
        self.view.set_page(pix, plot.sizes[self.page], keep)
        self.view.setAccessibleDescription(plot.alt + " Keys: up and down select a study, Enter shows its calculation, Escape "
                                           "clears the selection, page up and page down turn the page, plus and minus zoom, 0 "
                                           "resets the view.")
        self._pages()
        self.select(self.row, reveal=not keep)

    def _render(self, keep: bool) -> None:
        plot, page, v = self.plot, self.page, self.view
        dpi = fit_dpi(v.mode, v.free, v.room(), plot.sizes[page]) * v.devicePixelRatioF()
        if keep and (page, dpi) == self.drawn:
            return                               # this is the drawing that is shown
        self.drawn = page, dpi
        self._ask(lambda: (plot, "", plot.render("png", page, dpi)), keep)

    def _redraw(self) -> None:
        if self.plot is not None and self.isVisible():
            if self.waiting:
                self.again.start()               # after the page that is on its way
            else:
                self._render(keep=True)

    def _update(self) -> None:
        """Controls and table for the present plot, or for none."""
        has = self.plot is not None
        self.split.setVisible(has)
        for w in (*self.buttons.values(), self.sort):
            w.setEnabled(has)
        self.model.set_frame(table_to_frame(self.plot.table if has else Table("", ["row"], [])))
        fit_columns(self.table, 220)
        if not has:
            self.view.clear()
            self.where.setText("")
            say(self.selected, "")
        else:
            self._pages()

    def _pages(self) -> None:
        n = self.plot.pages
        self.where.setText(f"Page {self.page + 1} of {n}")
        self.buttons["prev"].setEnabled(self.page > 0)
        self.buttons["next"].setEnabled(self.page + 1 < n)

    def _to_page(self, page: int) -> None:
        self.page = page
        self.view.set_mark(None)
        self._pages()
        self._render(keep=False)

    def turn(self, d: int) -> None:
        if self.plot is not None and 0 <= self.page + d < self.plot.pages:
            self.row, self.view.chosen = None, False       # the selected study is on the page that is left
            self._to_page(self.page + d)

    # ---- selection ---------------------------------------------------------------------------------------------------------
    def select(self, row: int | None, from_table: bool = False, reveal: bool = True) -> None:
        self.row, self.view.chosen = row, row is not None
        at = self.plot.locate(row) if self.plot is not None and row is not None else None
        if at is None:
            self.view.set_mark(None)
            say(self.selected, "" if self.plot is None else "Select a study in the table or in the plot.")
            if not from_table:
                self.table.clearSelection()
            return
        if at[0] != self.page:
            self._to_page(at[0])                 # its frame is drawn when the page arrives
        elif not self.waiting:
            self.view.set_mark(at[1], reveal)
        say(self.selected, self.plot.tooltip(row).replace("\n", "; "), announce=True)
        if not from_table and "row" in self.model.frame.columns:
            hit = self.model.frame.index[self.model.frame["row"] == row]
            if len(hit):
                self.table.selectionModel().blockSignals(True)
                self.table.selectRow(self.model.view_row(int(hit[0])))
                self.table.selectionModel().blockSignals(False)
                self.table.scrollTo(self.table.currentIndex())
                self.table.viewport().update()

    def step(self, d: int) -> None:
        order = self.plot.order if self.plot is not None else []
        if order:
            i = order.index(self.row) + d if self.row in order else (0 if d > 0 else len(order) - 1)
            self.select(order[max(0, min(len(order) - 1, i))])

    def _point(self, fx: float, fy: float) -> None:
        row = self.plot.pick(self.page, fx, fy) if self.plot is not None else None
        if row is not None:
            self.select(row)

    def _tip(self, px: float, py: float) -> str | None:
        if self.plot is None or self.view._pix is None:
            return None
        w, h = self.view.size_shown()
        row = self.plot.pick(self.page, px / w, py / h)
        return self.plot.tooltip(row) if row is not None else None

    def _from_table(self, now: Any, _old: Any) -> None:
        if now.isValid() and "row" in self.model.frame.columns:
            v = self.model.frame["row"].iloc[self.model.source_row(now.row())]
            self.select(int(v) if v == v and v not in (None, "") else None, from_table=True)

    def _open(self) -> None:
        if self.row is not None:
            self.study_opened.emit(self.row)
