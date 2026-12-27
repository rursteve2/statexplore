"""Draw a `viz.payload.Payload` with QPainter (v1.5.0 MI workspace: missingness map, chain traces, observed vs imputed
distributions). Nothing is computed here: every mark is a stored payload row, drawn in DATA coordinates; style changes
only repaint (no refit, no new payload id). Each painted mark is recorded in `marks` as (layer id, kind, data
coordinates) so tests check that what is drawn is exactly the payload ("actual drawn layer checks").

Text alternative (keyboard / screen readers): `alt_text()` = title, axes, notes and the payload table; the canvas'
accessible description holds the same summary.
"""
from __future__ import annotations

import math
from typing import Any

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QWidget

from ...core import numfmt
from ...core.numfmt import Policy

AXIS_POLICY = Policy(sig=3, floor_decimals=0)
PALETTE = ["#1f5f99", "#c2571a", "#2e8b57", "#8e44ad", "#b03a48", "#6b7a8f", "#d4a017", "#17a2b8"]


def _fin(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _layer_panel(ly: Any, i: int) -> str:
    p = ly.rows.get("panel")
    return str(p[i]) if p and i < len(p) and p[i] is not None else ""


class PayloadCanvas(QWidget):
    def __init__(self, name: str = "Plot", parent: QWidget | None = None):
        super().__init__(parent)
        self.payload = None
        self.marks: list[tuple[str, str, tuple]] = []
        self.setMinimumSize(360, 240)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setAccessibleName(name)
        self._name = name

    def set_payload(self, payload: Any) -> None:
        self.payload = payload
        self.setAccessibleDescription(self.summary())
        self.update()

    # ---- text alternative ---------------------------------------------------------------------------------------------
    def summary(self) -> str:
        p = self.payload
        if p is None:
            return f"{self._name}: nothing drawn"
        n = sum(ly.n() for ly in p.layers)
        return (f"{p.title}. x: {p.xlab or 'x'}; y: {p.ylab or 'y'}. {len(p.layers)} layer(s), {n} drawn element(s). "
                + " ".join(p.notes))

    def alt_text(self) -> str:
        p = self.payload
        if p is None:
            return ""
        lines = [self.summary(), ""]
        for ly in p.layers:
            lines.append(f"[{ly.label}]")
            cols = [c for c in ("series", "panel", "x", "y", "xmin", "xmax", "q1", "med", "q3", "wlo", "whi")
                    if c in ly.rows]
            lines.append("\t".join(cols))
            for i in range(ly.n()):
                vals = []
                for c in cols:
                    v = ly.rows[c][i]
                    if c == "x" and p.x_categories and _fin(v) and float(v).is_integer() and 1 <= int(v) <= len(p.x_categories):
                        vals.append(str(p.x_categories[int(v) - 1]))
                    elif _fin(v):
                        vals.append(numfmt.fmt_num(v))
                    else:
                        vals.append("" if v is None else str(v))
                lines.append("\t".join(vals))
        return "\n".join(lines)

    # ---- geometry ------------------------------------------------------------------------------------------------------
    def _panels(self) -> list[str]:
        p = self.payload
        names = list(p.panels) if p is not None and p.panels else [""]
        return names

    def _range(self, panel: str) -> tuple[float, float, float, float]:
        xs: list[float] = []
        ys: list[float] = []
        p = self.payload
        for ly in p.layers:
            for i in range(ly.n()):
                if p.panels and _layer_panel(ly, i) != panel:
                    continue
                for c in ("x", "xmin", "xmax"):
                    v = ly.rows.get(c, [None] * (i + 1))[i] if c in ly.rows else None
                    if _fin(v):
                        xs.append(float(v))
                for c in ("y", "q1", "med", "q3", "wlo", "whi"):
                    v = ly.rows[c][i] if c in ly.rows else None
                    if _fin(v):
                        ys.append(float(v))
                if ly.kind in ("bar", "rect"):
                    ys.append(0.0)
        if p.x_categories:
            xs += [0.5, len(p.x_categories) + 0.5]
        if not xs:
            xs = [0.0, 1.0]
        if not ys:
            ys = [0.0, 1.0]
        x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
        if x0 == x1:
            x0, x1 = x0 - 0.5, x1 + 0.5
        if y0 == y1:
            y0, y1 = y0 - 0.5, y1 + 0.5
        pad = (y1 - y0) * 0.05
        return x0, x1, y0 - pad, y1 + pad

    def paintEvent(self, _e) -> None:  # noqa: N802 - Qt override
        self.marks = []
        qp = QPainter(self)
        qp.fillRect(self.rect(), QColor("white"))
        p = self.payload
        if p is None:
            qp.drawText(self.rect(), Qt.AlignCenter, "Nothing to draw yet")
            return
        qp.setRenderHint(QPainter.Antialiasing)
        qp.drawText(QRectF(0, 2, self.width(), 18), Qt.AlignHCenter, p.title)
        panels = self._panels()
        top, left, right, bottom = 24.0, 56.0, 12.0, 34.0
        h = (self.height() - top - bottom) / len(panels)
        series = list(p.series_order) or sorted({str(s) for ly in p.layers for s in ly.rows.get("series", [])})
        colour = {s: QColor(PALETTE[i % len(PALETTE)]) for i, s in enumerate(series)}
        for k, panel in enumerate(panels):
            area = QRectF(left, top + k * h + 4, self.width() - left - right, h - 12)
            self._draw_panel(qp, area, panel, colour)
        qp.setPen(QPen(QColor("#333")))
        qp.drawText(QRectF(left, self.height() - 16, self.width() - left - right, 14), Qt.AlignHCenter, p.xlab)
        # legend (series -> colour), one line at the bottom left
        x = 4.0
        for s in series[:6]:
            qp.setPen(QPen(colour[s], 6))
            qp.drawLine(QPointF(x, self.height() - 4), QPointF(x + 10, self.height() - 4))
            x += 14 + 6 * len(s[:28])
        qp.end()

    def _draw_panel(self, qp: QPainter, area: QRectF, panel: str, colour: dict) -> None:
        p = self.payload
        x0, x1, y0, y1 = self._range(panel)

        def X(v: float) -> float:
            return area.left() + (v - x0) / (x1 - x0) * area.width()

        def Y(v: float) -> float:
            return area.bottom() - (v - y0) / (y1 - y0) * area.height()

        qp.setPen(QPen(QColor("#888")))
        qp.drawRect(area)
        qp.setPen(QColor("#444"))
        qp.drawText(QRectF(0, area.top(), area.left() - 4, 14), Qt.AlignRight,
                    numfmt.fmt_num(y1, policy=AXIS_POLICY))
        qp.drawText(QRectF(0, area.bottom() - 14, area.left() - 4, 14), Qt.AlignRight,
                    numfmt.fmt_num(y0, policy=AXIS_POLICY))
        if panel:
            qp.drawText(QRectF(area.left() + 4, area.top() + 2, 200, 14), Qt.AlignLeft, panel)
        if p.x_categories:
            for i, c in enumerate(p.x_categories[:40]):
                qp.drawText(QRectF(X(i + 1) - 40, area.bottom() + 2, 80, 14), Qt.AlignHCenter, str(c)[:14])
        else:
            qp.drawText(QRectF(area.left(), area.bottom() + 2, 80, 14), Qt.AlignLeft, numfmt.fmt_num(x0, policy=AXIS_POLICY))
            qp.drawText(QRectF(area.right() - 80, area.bottom() + 2, 80, 14), Qt.AlignRight,
                        numfmt.fmt_num(x1, policy=AXIS_POLICY))
        for li, ly in enumerate(p.layers):
            rows = ly.rows
            idx = [i for i in range(ly.n()) if not p.panels or _layer_panel(ly, i) == panel]
            if not idx:
                continue
            ser = rows.get("series")
            col = colour.get(str(ser[idx[0]]) if ser else "", QColor(PALETTE[li % len(PALETTE)]))
            qp.setPen(QPen(col, 2))
            if ly.kind == "line":
                pts = [(rows["x"][i], rows["y"][i]) for i in idx if _fin(rows["x"][i]) and _fin(rows["y"][i])]
                for (a, b), (c, d) in zip(pts, pts[1:]):
                    qp.drawLine(QPointF(X(a), Y(b)), QPointF(X(c), Y(d)))
                for a, b in pts:
                    self.marks.append((ly.id, "line", (a, b)))
            elif ly.kind == "point":
                for i in idx:
                    a, b = rows["x"][i], rows["y"][i]
                    if _fin(a) and _fin(b):
                        c = colour.get(str(ser[i]) if ser else "", col)
                        qp.setPen(QPen(c, 1))
                        qp.setBrush(c)
                        qp.drawRect(QRectF(X(a) - 3, Y(b) - 1.5, 6, 3))
                        self.marks.append((ly.id, "point", (a, b)))
                qp.setBrush(Qt.NoBrush)
            elif ly.kind == "rect":
                for i in idx:
                    a, b, v = rows["xmin"][i], rows["xmax"][i], rows["y"][i]
                    if _fin(a) and _fin(b) and _fin(v):
                        qp.drawRect(QRectF(QPointF(X(a), Y(v)), QPointF(X(b), Y(max(0.0, y0)))))
                        self.marks.append((ly.id, "rect", (a, b, v)))
            elif ly.kind == "bar":
                k = len(p.layers)
                w = 0.8 / max(k, 1)
                for i in idx:
                    a, v = rows["x"][i], rows["y"][i]
                    if _fin(a) and _fin(v):
                        xl = a - 0.4 + li * w
                        qp.setBrush(col)
                        qp.drawRect(QRectF(QPointF(X(xl), Y(v)), QPointF(X(xl + w), Y(0.0))))
                        self.marks.append((ly.id, "bar", (a, v)))
                qp.setBrush(Qt.NoBrush)
            elif ly.kind == "box":
                for i in idx:
                    a = rows["x"][i]
                    q1, med, q3, wlo, whi = (rows[c][i] for c in ("q1", "med", "q3", "wlo", "whi"))
                    if not all(_fin(v) for v in (a, q1, med, q3, wlo, whi)):
                        continue
                    qp.drawRect(QRectF(QPointF(X(a - 0.25), Y(q3)), QPointF(X(a + 0.25), Y(q1))))
                    qp.drawLine(QPointF(X(a - 0.25), Y(med)), QPointF(X(a + 0.25), Y(med)))
                    qp.drawLine(QPointF(X(a), Y(q3)), QPointF(X(a), Y(whi)))
                    qp.drawLine(QPointF(X(a), Y(q1)), QPointF(X(a), Y(wlo)))
                    self.marks.append((ly.id, "box", (a, q1, med, q3, wlo, whi)))
