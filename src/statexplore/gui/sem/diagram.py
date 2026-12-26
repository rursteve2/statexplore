"""Editable path diagram of the shared SemModel (QGraphicsScene).

Drawing convention: latent factors are ellipses, observed variables rectangles, directed paths single-headed arrows
(factor -> indicator for loadings, predictor -> outcome for regressions), covariances double-headed arcs, and every
endogenous variable has an explicit residual (a small circle with an arrow into it). A dashed rectangle is a variable
placed on the canvas but not yet part of the model (it joins the model when it is connected).

Every edit (add factor, connect, delete) is a proposal to SemController.edit_params: the foundation validates it and a
refused edit (cycle, ambiguous name, ID column ...) leaves the model and the diagram unchanged. The diagram never holds
a second model: it is redrawn from the controller's model after each change. Positions the user drags are kept for the
session (per model version); the automatic layout is deterministic.
"""
from __future__ import annotations

import math
from typing import Any

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import (
    QBrush, QColor, QFont, QFontMetricsF, QPainter, QPainterPath, QPen, QPolygonF, QTransform,
)
from PySide6.QtWidgets import (
    QDialog, QDialogButtonBox, QFormLayout, QGraphicsItem, QGraphicsPathItem, QGraphicsScene, QGraphicsView,
    QLineEdit, QListWidget, QListWidgetItem, QToolButton, QVBoxLayout, QWidget,
)

from ...analysis.sem.model import Param
from ...analysis.sem.refusals import SemRefused
from ...analysis.sem.syntax import fmt_number

NODE_W, NODE_H, LAT_W, LAT_H = 92.0, 40.0, 120.0, 58.0
GAP_X, ROW_Y, RES_R = 26.0, 130.0, 11.0
BLOCK_Y = 250.0         # from a factor to the next one below it (its indicators and their residuals lie between)
MIN_SCALE = 0.75        # smallest scale of the default view: a name in Segoe UI is then still 7 px high (measured)
INK, LATENT_FILL, OBS_FILL, PENDING = QColor("#12263f"), QColor("#e3eefb"), QColor("#ffffff"), QColor("#8a97a8")


def _font(size: int = 10, bold: bool = False) -> QFont:
    f = QFont()
    f.setPointSize(size)
    f.setBold(bold)
    return f


def fit_label(text: str, font: QFont, w: float, h: float) -> str:
    """`text` unchanged when it fits a w x h box word-wrapped; else broken into the lines that fit, the last one
    showing the END of the name (long questionnaire items differ there). The tooltip has the full name."""
    m = QFontMetricsF(font)
    r = m.boundingRect(QRectF(0, 0, w, 1e4), Qt.AlignCenter | Qt.TextWordWrap, text)
    if r.width() <= w and r.height() <= h:
        return text
    lines, rest = [], text
    for _ in range(max(1, int(h / m.lineSpacing())) - 1):
        n = next((k for k in range(len(rest), 1, -1) if m.horizontalAdvance(rest[:k]) <= w), 1)
        if n < len(rest) and " " in rest[1:n + 1]:
            n = rest.rindex(" ", 1, n + 1)
        lines.append(rest[:n].strip())
        rest = rest[n:].strip()
        if not rest:
            break
    return "\n".join(lines + ([m.elidedText(rest, Qt.ElideLeft, w)] if rest else []))


class ZoomView(QGraphicsView):
    """The diagram view: zoom in / out (buttons, Ctrl + wheel), fit, reset, scroll bars. The default view shows the
    whole diagram whenever its labels stay readable at that size (scale >= `min_scale`); a larger diagram opens at
    `min_scale`, its lower limit, from the top left corner, to be scrolled (so a resize never makes the scale jump).
    Default and fit follow a resize until the user zooms.
    `page`: the scene is a drawn page (the publication diagram): its default view fits the width only and is never
    enlarged; one that is too wide opens at its bottom left."""

    def __init__(self, scene: QGraphicsScene, min_scale: float, page: bool = False):
        super().__init__(scene)
        self.min_scale, self.page, self.mode, self._outer = min_scale, page, "default", None
        if page:
            self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOn)      # a steady width to fit
        self.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)

    def content(self) -> QRectF:
        m = 0 if self.page else 10
        return self.scene().itemsBoundingRect().adjusted(-m, -m, m, m)

    def zoom(self, factor: float) -> None:
        self.mode = "user"
        now = self.transform().m11()
        k = min(4.0, max(0.02, now * factor)) / now
        self.scale(k, k)

    def fit_view(self) -> None:
        self.mode = "fit"
        self._show(self._whole_scale())

    def _whole_scale(self) -> float:
        """The scale that shows the whole content (without scroll bars, 2 px free on each side)."""
        r, v = self.content(), self.maximumViewportSize()
        return max(0.02, min((v.width() - 4) / r.width(), (v.height() - 4) / r.height()))

    def _show(self, scale: float) -> None:
        self.setSceneRect(self.content())           # also after nodes were dragged outside the former area
        self.setTransform(QTransform.fromScale(scale, scale))
        self.centerOn(self.content().center())

    def default_view(self) -> None:
        self.mode = "default"
        r, v = self.content(), self.maximumViewportSize()
        s = max(self.min_scale, min(1.0, v.width() / r.width()) if self.page else self._whole_scale())
        self._show(s)
        across, down = self.horizontalScrollBar(), self.verticalScrollBar()
        across.setValue(across.minimum())
        # a wide page has its factors, indicators and legend at the bottom, below tall covariance arcs: start there
        down.setValue(down.maximum() if self.page and s * r.width() > v.width() + 1 else down.minimum())

    def resizeEvent(self, event: Any) -> None:  # noqa: N802
        super().resizeEvent(event)
        outer, self._outer = self._outer, self.size()       # (scroll bars that come and go also resize the viewport)
        if outer != self._outer and self.mode != "user" and not self.scene().itemsBoundingRect().isEmpty():
            (self.fit_view if self.mode == "fit" else self.default_view)()

    def wheelEvent(self, event: Any) -> None:  # noqa: N802
        if event.modifiers() & Qt.ControlModifier:
            anchor = self.transformationAnchor()
            self.setTransformationAnchor(QGraphicsView.AnchorUnderMouse)
            self.zoom(1.2 if event.angleDelta().y() > 0 else 1 / 1.2)
            self.setTransformationAnchor(anchor)
            event.accept()
            return
        super().wheelEvent(event)

    def actions_spec(self) -> list[tuple[str, str, Any, str]]:
        """(key, text, action, tooltip) of the view buttons."""
        return [("zin", "+", lambda: self.zoom(1.2), "Zoom in"),
                ("zout", "−", lambda: self.zoom(1 / 1.2), "Zoom out"),
                ("fit", "Fit view", self.fit_view, "Show the whole diagram (the labels of a large one get small)"),
                ("reset", "Reset view", self.default_view, "Back to the default view: readable labels; scroll to "
                                                           "see the rest of a large diagram")]


def tool_button(text: str, action: Any, tip: str) -> QToolButton:
    b = QToolButton()
    b.setText(text)
    b.setToolTip(tip)
    b.setAccessibleName(tip)
    b.clicked.connect(lambda _c=False: action())
    return b


class NodeItem(QGraphicsItem):
    def __init__(self, name: str, kind: str, text: str, tip: str = ""):
        super().__init__()
        self.name, self.kind, self.text = name, kind, text          # kind: latent | observed | pending
        self.edges: list[Any] = []
        self.setFlags(QGraphicsItem.ItemIsMovable | QGraphicsItem.ItemIsSelectable | QGraphicsItem.ItemIsFocusable |
                      QGraphicsItem.ItemSendsGeometryChanges)
        self.setToolTip(tip or name)
        self.setZValue(2)

    def keyPressEvent(self, event: Any) -> None:  # noqa: N802
        """Keyboard route (review G-7): Tab moves the focus between variables, Space / Return toggles the selection
        (the selection order gives the path direction), arrow keys move the variable."""
        k = event.key()
        if k in (Qt.Key_Space, Qt.Key_Return, Qt.Key_Enter):
            self.setSelected(not self.isSelected())
            event.accept()
            return
        step = {Qt.Key_Left: (-20, 0), Qt.Key_Right: (20, 0), Qt.Key_Up: (0, -20), Qt.Key_Down: (0, 20)}.get(k)
        if step:
            self.moveBy(*step)
            event.accept()
            return
        super().keyPressEvent(event)

    @property
    def w(self) -> float:
        return LAT_W if self.kind == "latent" else NODE_W

    @property
    def h(self) -> float:
        return LAT_H if self.kind == "latent" else NODE_H

    def boundingRect(self) -> QRectF:  # noqa: N802
        return QRectF(-self.w / 2 - 2, -self.h / 2 - 2, self.w + 4, self.h + 4)

    def paint(self, p: QPainter, _opt: Any, _w: Any = None) -> None:
        r = QRectF(-self.w / 2, -self.h / 2, self.w, self.h)
        pen = QPen(PENDING if self.kind == "pending" else INK, 2.4 if self.isSelected() else 1.4)
        if self.kind == "pending":
            pen.setStyle(Qt.DashLine)
        if self.hasFocus():
            pen.setWidthF(3.0)
        if self.isSelected():
            pen.setColor(QColor("#c0392b"))
        p.setPen(pen)
        p.setBrush(QBrush(LATENT_FILL if self.kind == "latent" else OBS_FILL))
        if self.kind == "latent":
            p.drawEllipse(r)
        else:
            p.drawRect(r)
        p.setPen(QPen(INK))
        f = _font(10, self.kind == "latent")
        p.setFont(f)
        box = self.label_rect()
        shown = fit_label(self.text, f, box.width(), box.height())
        if shown == self.text:
            box = r.adjusted(3, 0, -3, 0)
        p.drawText(box, Qt.AlignCenter | Qt.TextWordWrap, shown)

    def label_rect(self) -> QRectF:
        """The part of the node a name may use (inside the ellipse for a factor)."""
        dx, dy = (0.12 * self.w, 0.17 * self.h) if self.kind == "latent" else (3.0, 1.0)
        return QRectF(-self.w / 2 + dx, -self.h / 2 + dy, self.w - 2 * dx, self.h - 2 * dy)

    def border_point(self, toward: QPointF) -> QPointF:
        """Where the line from the centre toward `toward` leaves the node outline."""
        c = self.pos()
        dx, dy = toward.x() - c.x(), toward.y() - c.y()
        if abs(dx) < 1e-9 and abs(dy) < 1e-9:
            return QPointF(c)
        a, b = self.w / 2, self.h / 2
        if self.kind == "latent":
            t = 1.0 / math.sqrt((dx / a) ** 2 + (dy / b) ** 2)
        else:
            t = min(a / abs(dx) if dx else math.inf, b / abs(dy) if dy else math.inf)
        return QPointF(c.x() + dx * t, c.y() + dy * t)

    def itemChange(self, change: Any, value: Any) -> Any:  # noqa: N802
        if change == QGraphicsItem.ItemPositionHasChanged:
            for e in self.edges:
                e.update_path()
            sc = self.scene()
            if sc is not None and hasattr(sc, "moved"):
                sc.moved(self)
        return super().itemChange(change, value)


def _arrow_head(tip: QPointF, frm: QPointF, size: float = 9.0) -> QPolygonF:
    ang = math.atan2(tip.y() - frm.y(), tip.x() - frm.x())
    left = QPointF(tip.x() - size * math.cos(ang - 0.4), tip.y() - size * math.sin(ang - 0.4))
    right = QPointF(tip.x() - size * math.cos(ang + 0.4), tip.y() - size * math.sin(ang + 0.4))
    return QPolygonF([tip, left, right])


class EdgeItem(QGraphicsPathItem):
    """A directed path (=~ / ~) or a covariance arc (~~ between two variables). `key` is the parameter key."""

    def __init__(self, param: Param, a: NodeItem, b: NodeItem, kind: str, text: str = ""):
        super().__init__()
        self.param, self.key, self.a, self.b, self.kind, self.text = param, param.key(), a, b, kind, text
        self.setFlags(QGraphicsItem.ItemIsSelectable)
        self.setZValue(1)
        self.setToolTip(param.text() + (f"   [{text}]" if text else ""))
        a.edges.append(self)
        b.edges.append(self)
        self._heads: list[QPolygonF] = []
        self._label_pos = QPointF()
        self.update_path()

    def update_path(self) -> None:
        a, b = self.a.pos(), self.b.pos()
        path = QPainterPath()
        if self.kind == "cov":
            mid = QPointF((a.x() + b.x()) / 2, (a.y() + b.y()) / 2)
            dx, dy = b.x() - a.x(), b.y() - a.y()
            ln = math.hypot(dx, dy) or 1.0
            nx, ny = dy / ln, -dx / ln                         # bulge to the left of a->b
            if ny > 0:                                         # prefer bulging upward / outward
                nx, ny = -nx, -ny
            bulge = 0.28 * ln + 22
            ctrl = QPointF(mid.x() + nx * bulge, mid.y() + ny * bulge)
            pa, pb = self.a.border_point(ctrl), self.b.border_point(ctrl)
            path.moveTo(pa)
            path.quadTo(ctrl, pb)
            self._heads = [_arrow_head(pa, ctrl), _arrow_head(pb, ctrl)]
            self._label_pos = QPointF(0.25 * pa.x() + 0.5 * ctrl.x() + 0.25 * pb.x(),
                                      0.25 * pa.y() + 0.5 * ctrl.y() + 0.25 * pb.y())
        else:
            pa, pb = self.a.border_point(b), self.b.border_point(a)
            path.moveTo(pa)
            path.lineTo(pb)
            self._heads = [_arrow_head(pb, pa)]
            self._label_pos = QPointF(0.55 * pa.x() + 0.45 * pb.x(), 0.55 * pa.y() + 0.45 * pb.y())
        self.prepareGeometryChange()
        self.setPath(path)

    def boundingRect(self) -> QRectF:  # noqa: N802
        return super().boundingRect().adjusted(-40, -14, 40, 14)

    def paint(self, p: QPainter, _opt: Any, _w: Any = None) -> None:
        col = QColor("#c0392b") if self.isSelected() else INK
        p.setPen(QPen(col, 2.2 if self.isSelected() else 1.2))
        p.setBrush(Qt.NoBrush)
        p.drawPath(self.path())
        p.setBrush(QBrush(col))
        for h in self._heads:
            p.drawPolygon(h)
        if self.text:
            p.setFont(_font(9))
            r = QRectF(self._label_pos.x() - 38, self._label_pos.y() - 9, 76, 18)
            p.setPen(Qt.NoPen)
            p.setBrush(QBrush(QColor(255, 255, 255, 230)))
            p.drawRect(r)
            p.setPen(QPen(col))
            p.drawText(r, Qt.AlignCenter, self.text)


class ResidualItem(QGraphicsItem):
    """The explicit residual of an endogenous variable: a small circle with an arrow into the variable."""

    def __init__(self, node: NodeItem, below: bool, text: str = ""):
        super().__init__()
        self.node, self.below, self.text = node, below, text
        node.edges.append(self)
        self.setZValue(1)
        self.setToolTip(f"residual of {node.name}" + (f" [{text}]" if text else ""))
        self.update_path()

    def update_path(self) -> None:
        self.prepareGeometryChange()
        off = self.node.h / 2 + 34
        c = self.node.pos()
        self.setPos(QPointF(c.x(), c.y() + (off if self.below else -off)))

    def boundingRect(self) -> QRectF:  # noqa: N802
        return QRectF(-RES_R - 30, -RES_R - 30, 2 * RES_R + 60, 2 * RES_R + 60)

    def paint(self, p: QPainter, _opt: Any, _w: Any = None) -> None:
        p.setPen(QPen(INK, 1.1))
        p.setBrush(QBrush(QColor("#fdf6e3")))
        p.drawEllipse(QPointF(0, 0), RES_R, RES_R)
        p.setFont(_font(8))
        p.drawText(QRectF(-RES_R, -RES_R, 2 * RES_R, 2 * RES_R), Qt.AlignCenter, "e")
        sgn = -1 if self.below else 1
        start = QPointF(0, sgn * RES_R)
        tip = QPointF(0, sgn * 34.0)
        p.drawLine(start, tip)
        p.setBrush(QBrush(INK))
        p.drawPolygon(_arrow_head(tip, start, 7))
        if self.text:
            p.drawText(QRectF(RES_R + 2, -9, 60, 18), Qt.AlignLeft | Qt.AlignVCenter, self.text)


class SemScene(QGraphicsScene):
    def __init__(self, diagram: "SemDiagram"):
        super().__init__()
        self.diagram = diagram

    def moved(self, node: NodeItem) -> None:
        if not self.diagram._building:
            self.diagram.positions[node.name] = (node.pos().x(), node.pos().y())


def _mod_text(p: Param) -> str:
    bits = []
    if p.value is not None:
        bits.append(",".join("NA" if v is None else fmt_number(v) for v in p.value))
    if p.label is not None:
        bits.append(",".join(p.label))
    return " ".join(bits)


def auto_layout(model: Any, pending: list[str]) -> dict[str, tuple[float, float]]:
    """Deterministic layout: each factor with its indicators in a block (indicators one row below), blocks in columns
    by structural depth (predictors left of outcomes), observed structural variables at factor height."""
    lat = model.latents() if model is not None else []
    params = list(model.params) if model is not None else []
    indicators: dict[str, list[str]] = {}
    placed_ind: set[str] = set()
    for p in params:
        if p.op == "=~" and p.rhs not in lat and p.rhs not in placed_ind:
            indicators.setdefault(p.lhs, []).append(p.rhs)
            placed_ind.add(p.rhs)
    obs = model.observed() if model is not None else []
    structural = lat + [n for n in obs if n not in placed_ind] + [n for n in pending if n not in obs]
    edges = [(p.rhs, p.lhs) for p in params if p.op == "~"] + [(p.lhs, p.rhs) for p in params
                                                               if p.op == "=~" and p.rhs in lat]
    depth = {n: 0 for n in structural}
    for _ in range(len(structural)):
        changed = False
        for a, b in edges:
            if a in depth and b in depth and depth[b] < depth[a] + 1:
                depth[b] = depth[a] + 1
                changed = True
        if not changed:
            break
    cols: dict[int, list[str]] = {}
    for n in structural:
        cols.setdefault(depth[n], []).append(n)
    pos: dict[str, tuple[float, float]] = {}
    x0 = 0.0
    for d in sorted(cols):
        widths = [max(LAT_W, len(indicators.get(n, [])) * (NODE_W + GAP_X) - GAP_X) for n in cols[d]]
        colw = max(widths) if widths else LAT_W
        y = 0.0
        for n, w in zip(cols[d], widths):
            cx = x0 + colw / 2
            pos[n] = (cx, y)
            ind = indicators.get(n, [])
            span = len(ind) * (NODE_W + GAP_X) - GAP_X
            for i, x in enumerate(ind):
                pos[x] = (cx - span / 2 + NODE_W / 2 + i * (NODE_W + GAP_X), y + ROW_Y)
            y += BLOCK_Y if ind else ROW_Y
        x0 += colw + 3 * GAP_X
    return pos


class FactorDialog(QDialog):
    def __init__(self, candidates: list[tuple[str, str]], parent: QWidget | None = None):
        super().__init__(parent)
        self.setWindowTitle("Add factor")
        lay = QFormLayout(self)
        self.name = QLineEdit()
        self.name.setAccessibleName("Factor name")
        lay.addRow("Factor name", self.name)
        self.items = QListWidget()
        self.items.setAccessibleName("Indicators")
        for n, t in candidates:
            it = QListWidgetItem(t)
            it.setData(Qt.UserRole, n)
            it.setFlags(it.flags() | Qt.ItemIsUserCheckable)
            it.setCheckState(Qt.Unchecked)
            self.items.addItem(it)
        lay.addRow("Indicators", self.items)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        lay.addRow(bb)

    def chosen(self) -> tuple[str, list[str]]:
        return self.name.text().strip(), [self.items.item(i).data(Qt.UserRole) for i in range(self.items.count())
                                          if self.items.item(i).checkState() == Qt.Checked]


class SemDiagram(QWidget):
    """Toolbar + view. Public edit API (also used by the toolbar): add_factor, add_variable, connect, delete_selected."""
    message = Signal(str)

    def __init__(self, controller: Any):
        super().__init__()
        self.ctl = controller
        self.scene = SemScene(self)
        self.view = ZoomView(self.scene, MIN_SCALE)
        self.view.setDragMode(QGraphicsView.RubberBandDrag)
        self.view.setAccessibleName("Path diagram")
        self.nodes: dict[str, NodeItem] = {}
        self.edges: list[EdgeItem] = []
        self.pending: list[str] = []
        self.positions: dict[str, tuple[float, float]] = {}
        self._order: list[str] = []          # selected node names in selection order (path direction)
        self._building = False
        self.scene.selectionChanged.connect(self._selection_changed)
        from ..widgets.layout import FlowLayout

        barw = QWidget()
        bar = FlowLayout(barw)
        self.buttons: dict[str, QToolButton] = {}
        for key, text, fn, tip in (
                ("factor", "Add factor…", self._add_factor_dialog, "New latent factor with indicators"),
                ("variable", "Add variable…", self._add_variable_dialog, "Place an observed variable (joins the "
                                                                          "model when connected)"),
                ("loading", "Loading →", lambda: self.connect_selected("=~"), "Factor -> indicator (first selected "
                                                                               "-> second selected)"),
                ("regression", "Regression →", lambda: self.connect_selected("~"), "Predictor -> outcome (first "
                                                                                   "selected -> second selected)"),
                ("covariance", "Covariance ↔", lambda: self.connect_selected("~~"), "Covariance of the two selected"),
                ("delete", "Delete", self.delete_selected, "Remove the selected paths / variables from the model"),
                ("layout", "Auto layout", self.reset_layout, "Rearrange automatically"),
                *self.view.actions_spec()):
            self.buttons[key] = tool_button(text, fn, tip)
            bar.addWidget(self.buttons[key])
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(barw)
        lay.addWidget(self.view, 1)
        self._pos_by_slot: dict[str, dict[str, tuple[float, float]]] = {}
        self._slot_id: str | None = None
        self.view.setFocusPolicy(Qt.StrongFocus)
        self.view.installEventFilter(self)            # Delete / Backspace removes the selection (keyboard route)

    def eventFilter(self, obj: Any, event: Any) -> bool:  # noqa: N802
        from PySide6.QtCore import QEvent

        if obj is self.view and event.type() == QEvent.KeyPress and event.key() in (Qt.Key_Delete, Qt.Key_Backspace):
            self.delete_selected()
            return True
        return super().eventFilter(obj, event)

    # ---- drawing -------------------------------------------------------------------------------------------------
    def _display(self, n: str) -> tuple[str, str]:
        ds = self.ctl.dataset
        if ds is not None and n in ds.variables:
            v = ds.var(n)
            tip = f"{n}" + (f" — {v.display_name}" if v.display_name != n else "") + (f" — {v.label}" if v.label else "")
            return v.display_name, tip
        return n, f"factor {n}"

    def rebuild(self) -> None:
        sid = self.ctl.slot.id if self.ctl.slot else None
        if sid != self._slot_id:
            if self._slot_id is not None:
                self._pos_by_slot[self._slot_id] = self.positions
            self.positions = dict(self._pos_by_slot.get(sid, {}))
            if self._slot_id is not None and sid is not None and not self.positions:
                self.positions = dict(self._pos_by_slot.get(self._slot_id, {}))   # a copy starts with the same layout
            self._slot_id = sid
        self._building = True
        self.scene.clear()
        self.nodes, self.edges, self._order = {}, [], []
        m = self.ctl.model
        lat = set(m.latents()) if m is not None else set()
        obs = m.observed() if m is not None else []
        self.pending = [n for n in self.pending if n not in obs]
        auto = auto_layout(m, self.pending)
        for n in (m.latents() if m else []) + obs + self.pending:
            text, tip = self._display(n)
            kind = "latent" if n in lat else "pending" if n in self.pending else "observed"
            node = NodeItem(n, kind, text, tip)
            x, y = self.positions.get(n, auto.get(n, (0.0, 0.0)))
            node.setPos(x, y)
            self.scene.addItem(node)
            self.nodes[n] = node
        if m is not None:
            residual_text: dict[str, str] = {}
            for p in m.params:
                if p.op == "~~" and p.lhs == p.rhs:
                    residual_text[p.lhs] = _mod_text(p) or "var"
            for p in m.params:
                if p.op == "=~":
                    e = EdgeItem(p, self.nodes[p.lhs], self.nodes[p.rhs], "path", _mod_text(p))
                elif p.op == "~":
                    e = EdgeItem(p, self.nodes[p.rhs], self.nodes[p.lhs], "path", _mod_text(p))
                elif p.op == "~~" and p.lhs != p.rhs:
                    e = EdgeItem(p, self.nodes[p.lhs], self.nodes[p.rhs], "cov", _mod_text(p))
                else:
                    continue
                self.scene.addItem(e)
                self.edges.append(e)
            ind = {p.rhs for p in m.params if p.op == "=~"}
            for n in m.endogenous():
                node = self.nodes[n]
                txt = residual_text.get(n, "")
                self.scene.addItem(ResidualItem(node, below=n in ind and n not in lat, text="" if txt == "var" else
                                                txt))
        self._building = False
        self.view.setSceneRect(self.view.content())

    def fit_view(self) -> None:
        self.view.fit_view()

    def default_view(self) -> None:
        self.view.default_view()

    def reset_layout(self) -> None:
        self.positions = {}
        self.rebuild()
        self.default_view()

    # ---- selection -----------------------------------------------------------------------------------------------
    def _selection_changed(self) -> None:
        if self._building:
            return
        sel = {it.name for it in self.scene.selectedItems() if isinstance(it, NodeItem)}
        self._order = [n for n in self._order if n in sel] + sorted(n for n in sel if n not in self._order)

    def select(self, *names: str) -> None:
        """Select nodes in this order (the first is the path's source)."""
        self.scene.clearSelection()
        self._order = []
        for n in names:
            self.nodes[n].setSelected(True)
            self._order = [x for x in self._order if x != n] + [n]

    def select_edge(self, key: tuple[str, str, str]) -> None:
        self.scene.clearSelection()
        for e in self.edges:
            if e.key == key:
                e.setSelected(True)

    # ---- edits ---------------------------------------------------------------------------------------------------
    def _eligible(self) -> list[tuple[str, str]]:
        from .builder import ineligible_reason

        ds = self.ctl.dataset
        if ds is None:
            return []
        return [(n, ds.var(n).display_name + (f" ({n})" if ds.var(n).display_name != n else ""))
                for n in ds.variables if not ineligible_reason(ds, n)]

    def _add_factor_dialog(self) -> None:
        dlg = FactorDialog(self._eligible(), self)
        if dlg.exec() == QDialog.Accepted:
            self.add_factor(*dlg.chosen())

    def _add_variable_dialog(self) -> None:
        from PySide6.QtWidgets import QInputDialog

        items = self._eligible()
        if not items:
            return
        text, ok = QInputDialog.getItem(self, "Add variable", "Observed variable", [t for _, t in items], 0, False)
        if ok:
            self.add_variable(dict((t, n) for n, t in items)[text])

    def add_factor(self, name: str, indicators: list[str]) -> bool:
        if not name or not indicators:
            self.message.emit("A factor needs a name and at least one indicator.")
            return False
        return self.ctl.edit_params(lambda ps: ps + [Param("=~", name, i) for i in indicators], "diagram")

    def add_variable(self, name: str) -> None:
        m = self.ctl.model
        if name in self.pending or (m is not None and name in m.observed()):
            return
        self.pending.append(name)
        self.rebuild()

    def connect_selected(self, op: str) -> bool:
        if len(self._order) != 2:
            self.message.emit("Select exactly two variables: first the source, then the target.")
            return False
        return self.connect(op, *self._order)

    def connect(self, op: str, a: str, b: str) -> bool:
        """op '=~' (factor a measured by b), '~' (path a -> b: b regressed on a) or '~~' (covariance)."""
        try:
            p = Param("=~", a, b) if op == "=~" else Param("~", b, a) if op == "~" else Param("~~", a, b)
        except SemRefused as e:
            self.ctl.refused.emit(e, "diagram")
            return False
        return self.ctl.edit_params(lambda ps: ps + [p], "diagram")

    def delete_selected(self) -> bool:
        keys = {e.key for e in self.scene.selectedItems() if isinstance(e, EdgeItem)}
        names = {n.name for n in self.scene.selectedItems() if isinstance(n, NodeItem)}
        return self.delete(keys, names)

    def delete(self, keys: set, names: set) -> bool:
        pend = {n for n in names if n in self.pending}
        if pend:
            self.pending = [n for n in self.pending if n not in pend]
        names = names - pend
        if not keys and not names:
            self.rebuild()
            return bool(pend)
        m = self.ctl.model
        if m is None:
            return False
        from dataclasses import replace

        def keep(p: Param) -> bool:
            return p.key() not in keys and p.lhs not in names and p.rhs not in names

        params = tuple(p for p in m.params if keep(p))
        o = m.options
        opts = replace(o, ordered=tuple(n for n in o.ordered if n not in names),
                       treat_continuous=tuple(n for n in o.treat_continuous if n not in names),
                       not_identifiers=tuple(n for n in o.not_identifiers if n not in names),
                       group_partial=tuple(r for r in o.group_partial if not any(n in r.split() for n in names)))
        return self.ctl.apply(replace(m, params=params, options=opts), "diagram")
