"""Draw a Teaching Studio simulation payload (teaching_library.simulate) with QPainter: deterministic layers in data
coordinates, no computation here. The payload's alt_text is the widget's accessible description (text alternative)."""
from __future__ import annotations

import math
from typing import Any

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import QSizePolicy, QWidget

PALETTE = ("#2b6cb0", "#c05621", "#2f855a", "#6b46c1", "#b83280", "#4a5568")


class SimPlot(QWidget):
    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.payload: dict[str, Any] | None = None
        self.setMinimumHeight(240)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setAccessibleName("Simulation plot")

    def set_payload(self, payload: dict[str, Any] | None) -> None:
        self.payload = payload
        self.setAccessibleDescription((payload or {}).get("alt_text", "No simulation has been run."))
        self.setToolTip((payload or {}).get("alt_text", ""))
        self.update()

    # ---- ranges -------------------------------------------------------------------------------------------------
    def _ranges(self) -> tuple[float, float, float, float, bool]:
        xs: list[float] = []
        ys: list[float] = [0.0]
        cat = False
        for L in self.payload.get("layers", []):
            k = L["kind"]
            if k == "hist":
                xs += [L["edges"][0], L["edges"][-1]]
                ys += [max(L["counts"] or [0])]
            elif k == "vline":
                xs.append(L["x"])
            elif k == "hline":
                ys.append(L["y"])
            elif k == "intervals":
                xs += list(L["lo"]) + list(L["hi"])
                ys += [len(L["lo"]) + 1]
            elif k == "points":
                xs += list(L["x"])
                ys += list(L["y"])
            elif k == "lines":
                xs += list(L["x"])
                ys += list(L["y"])
            elif k == "bars":
                cat = True
                ys += list(L["values"]) + [v for v in L.get("lo", []) if v is not None] + \
                    [v for v in L.get("hi", []) if v is not None]
                xs += [0, len(L["values"])]
        xs = [x for x in xs if isinstance(x, (int, float)) and math.isfinite(x)] or [0.0, 1.0]
        ys = [y for y in ys if isinstance(y, (int, float)) and math.isfinite(y)] or [0.0, 1.0]
        x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
        if x1 == x0:
            x0, x1 = x0 - 1, x1 + 1
        if y1 == y0:
            y0, y1 = y0 - 1, y1 + 1
        pad = (y1 - y0) * 0.06
        return x0, x1, y0 - (pad if y0 < 0 else 0), y1 + pad, cat

    def paintEvent(self, _e) -> None:   # noqa: N802 (Qt)
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.fillRect(self.rect(), QColor("white"))
        if not self.payload:
            p.drawText(self.rect(), Qt.AlignCenter, "Run the simulation to see the plot.")
            return
        r = QRectF(self.rect()).adjusted(56, 28, -16, -40)
        x0, x1, y0, y1, cat = self._ranges()
        X = lambda v: r.left() + (v - x0) / (x1 - x0) * r.width()      # noqa: E731
        Y = lambda v: r.bottom() - (v - y0) / (y1 - y0) * r.height()   # noqa: E731
        p.setPen(QPen(QColor("#333")))
        f = QFont(self.font())
        f.setBold(True)
        p.setFont(f)
        p.drawText(QRectF(0, 4, self.width(), 20), Qt.AlignCenter, self.payload.get("title", ""))
        p.setFont(self.font())
        p.drawRect(r)
        for i in range(5):
            yv = y0 + (y1 - y0) * i / 4
            p.drawText(QRectF(0, Y(yv) - 8, 52, 16), Qt.AlignRight | Qt.AlignVCenter, f"{yv:.3g}")
            if not cat:
                xv = x0 + (x1 - x0) * i / 4
                p.drawText(QRectF(X(xv) - 30, r.bottom() + 2, 60, 16), Qt.AlignCenter, f"{xv:.3g}")
        p.drawText(QRectF(0, self.height() - 18, self.width(), 16), Qt.AlignCenter, self.payload.get("xlab", ""))
        legend: list[tuple[str, QColor]] = []
        ci = 0
        for L in self.payload.get("layers", []):
            k = L["kind"]
            col = QColor(PALETTE[ci % len(PALETTE)])
            if k == "hist":
                col.setAlpha(110)
                p.setPen(Qt.NoPen)
                p.setBrush(col)
                e, c = L["edges"], L["counts"]
                for j, cnt in enumerate(c):
                    p.drawRect(QRectF(QPointF(X(e[j]), Y(cnt)), QPointF(X(e[j + 1]), Y(0))))
                legend.append((L.get("label", ""), col))
                ci += 1
            elif k in ("vline", "hline"):
                pen = QPen(QColor("#c53030" if L.get("role") != "critical" else "#555"), 2, Qt.DashLine)
                p.setPen(pen)
                if k == "vline":
                    p.drawLine(QPointF(X(L["x"]), r.top()), QPointF(X(L["x"]), r.bottom()))
                else:
                    p.drawLine(QPointF(r.left(), Y(L["y"])), QPointF(r.right(), Y(L["y"])))
                legend.append((L.get("label", ""), pen.color()))
            elif k == "intervals":
                for j, (lo, hi, cov) in enumerate(zip(L["lo"], L["hi"], L["covers"])):
                    p.setPen(QPen(QColor("#2b6cb0" if cov else "#c53030"), 1.5))
                    p.drawLine(QPointF(X(lo), Y(j + 1)), QPointF(X(hi), Y(j + 1)))
                legend += [("covers the true value", QColor("#2b6cb0")), ("misses", QColor("#c53030"))]
            elif k == "points":
                p.setPen(Qt.NoPen)
                p.setBrush(QColor(43, 108, 176, 140))
                for xv, yv in zip(L["x"], L["y"]):
                    p.drawEllipse(QPointF(X(xv), Y(yv)), 3, 3)
            elif k == "abline":
                p.setPen(QPen(QColor("#c05621"), 2))
                p.drawLine(QPointF(X(x0), Y(L["intercept"] + L["slope"] * x0)),
                           QPointF(X(x1), Y(L["intercept"] + L["slope"] * x1)))
                legend.append((L.get("label", ""), QColor("#c05621")))
            elif k == "lines":
                p.setPen(QPen(col, 2))
                pts = [QPointF(X(a), Y(b)) for a, b in zip(L["x"], L["y"])]
                for a, b in zip(pts, pts[1:]):
                    p.drawLine(a, b)
                legend.append((L.get("label", ""), col))
                ci += 1
            elif k == "bars":
                n = len(L["values"])
                for j, v in enumerate(L["values"]):
                    c2 = QColor(PALETTE[j % len(PALETTE)])
                    c2.setAlpha(160)
                    p.setPen(Qt.NoPen)
                    p.setBrush(c2)
                    p.drawRect(QRectF(QPointF(X(j + 0.15), Y(v)), QPointF(X(j + 0.85), Y(0))))
                    lo, hi = (L.get("lo") or [None] * n)[j], (L.get("hi") or [None] * n)[j]
                    if lo is not None and hi is not None:
                        p.setPen(QPen(QColor("#222"), 1.5))
                        p.drawLine(QPointF(X(j + 0.5), Y(lo)), QPointF(X(j + 0.5), Y(hi)))
                    p.setPen(QColor("#222"))
                    p.drawText(QRectF(X(j), r.bottom() + 2, X(j + 1) - X(j), 16), Qt.AlignCenter,
                               str(L["labels"][j]))
        y = r.top() + 4
        for lab, c in legend:
            if not lab:
                continue
            p.setPen(Qt.NoPen)
            p.setBrush(c)
            p.drawRect(QRectF(r.right() - 190, y + 3, 10, 10))
            p.setPen(QColor("#222"))
            p.drawText(QRectF(r.right() - 176, y, 172, 16), Qt.AlignLeft | Qt.AlignVCenter, lab)
            y += 16
