"""Standard plots window (B-07): draws the stored plot data of one result with QPainter.

Nothing here runs R or refits: the panels come from `analysis.plots.panels(result)` (stored values only), and the style
controls (point size, raw points, intervals) only repaint. Every drawn mark is recorded in `canvas.marks` in DATA
coordinates next to its pixel position, so tests can check that what is drawn is exactly the stored data.
"""
from __future__ import annotations

import math
from typing import Any

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QDialogButtonBox, QHBoxLayout, QLabel, QSpinBox, QVBoxLayout, QWidget,
)

from ...analysis import plots as std
from ...core.numfmt import Policy
from ...export.safe_text import csv_text

AXIS_POLICY = Policy(sig=3, floor_decimals=0)      # A11: axis end labels (adaptive, no decimal floor)


def _finite(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


class PlotCanvas(QWidget):
    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.panel: dict[str, Any] | None = None
        self.point_size = 4
        self.show_raw = True
        self.show_intervals = True
        self.marks: list[tuple[str, tuple, tuple]] = []      # (mark, data coords, pixel coords) of the last paint
        self.setMinimumSize(420, 300)

    def set_panel(self, panel: dict[str, Any] | None) -> None:
        self.panel = panel
        self.setAccessibleName(f"Plot: {panel['title']}" if panel else "Plot")
        self.update()

    # ---- coordinates ------------------------------------------------------------------------------------------------------
    def _ranges(self, p: dict[str, Any]) -> tuple[float, float, float, float]:
        xs, ys = [], []
        t = p["type"]
        if t in ("scatter", "line_band"):
            xs = [v for v in p["x"] if _finite(v)]
            ys = [v for v in p["y"] if _finite(v)]
            if t == "line_band" and self.show_intervals:
                ys += [v for v in p["lo"] + p["hi"] if _finite(v)]
        elif t in ("points_ci", "forest"):
            n = len(p["y"])
            xs = [0.5, n + 0.5]
            ys = [v for v in p["y"] if _finite(v)]
            if self.show_intervals:
                ys += [v for v in p["lo"] + p["hi"] if _finite(v)]
            if t == "points_ci" and self.show_raw and p.get("raw"):
                ys += [v for v in p["raw"][1] if _finite(v)]
            if t == "forest" and _finite(p.get("null")):
                ys.append(p["null"])
        elif t == "estimate_ci":
            xs = [0.5, 1.5]
            ys = [v for v in (p.get("y"), p.get("lo"), p.get("hi"), p.get("null")) if _finite(v)]
        elif t == "strip":
            xs = [0.5, 1.5]
            ys = [v for v in p["y"] if _finite(v)] + ([p["ref"]] if _finite(p.get("ref")) else [])
        elif t == "pairs":
            xs = [0.5, 2.5]
            ys = [v for v in p["a"] + p["b"] if _finite(v)]
        elif t == "interaction":
            xs = [0.5, len(p["categories"]) + 0.5]
            for se in p["series"]:
                ys += [v for v in se["y"] if _finite(v)]
                if self.show_intervals:
                    ys += [v for v in se["lo"] + se["hi"] if _finite(v)]
        elif t == "trajectories":
            for se in p["series"]:
                xs += [v for v in se["x"] if _finite(v)]
                ys += [v for v in se["y"] if _finite(v)]
                if self.show_intervals:
                    ys += [v for v in se["lo"] + se["hi"] if _finite(v)]
            if self.show_raw:
                for rx, ry in p["raw"].values():
                    xs += [v for v in rx if _finite(v)]
                    ys += [v for v in ry if _finite(v)]
        if p.get("log"):
            ys = [math.log(v) for v in ys if v > 0]       # a 0 / negative bound has no log position (AUD9-07b)
        if not xs or not ys:
            return 0.0, 1.0, 0.0, 1.0
        x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
        if x1 == x0:
            x0, x1 = x0 - 1, x1 + 1
        if y1 == y0:
            y0, y1 = y0 - 1, y1 + 1
        pad = (y1 - y0) * 0.05
        return x0, x1, y0 - pad, y1 + pad

    def to_px(self, x: float, y: float) -> tuple[float, float]:
        r = self._plot_rect
        x0, x1, y0, y1 = self._rng
        if self.panel and self.panel.get("log"):
            y = math.log(y) if y > 0 else y0 - (y1 - y0)     # beyond the bottom edge, never log(0) (AUD9-07b)
        return (r.left() + (x - x0) / (x1 - x0) * r.width(), r.bottom() - (y - y0) / (y1 - y0) * r.height())

    # ---- painting ----------------------------------------------------------------------------------------------------------
    def paintEvent(self, _e) -> None:  # noqa: N802
        self.marks = []
        qp = QPainter(self)
        qp.setRenderHint(QPainter.Antialiasing)
        qp.fillRect(self.rect(), QColor("white"))
        p = self.panel
        if not p:
            qp.drawText(self.rect(), Qt.AlignCenter, "No plot")
            return
        self._plot_rect = QRectF(60, 30, max(self.width() - 80, 10), max(self.height() - 70, 10))
        self._rng = self._ranges(p)
        qp.setPen(QPen(QColor("#888"), 1))
        qp.drawRect(self._plot_rect)
        qp.setPen(QColor("#12263f"))
        qp.drawText(QRectF(0, 4, self.width(), 22), Qt.AlignCenter, p["title"])
        x0, x1, y0, y1 = self._rng
        lo_lab = math.exp(y0) if p.get("log") else y0
        hi_lab = math.exp(y1) if p.get("log") else y1
        from ...core import numfmt

        # A11: axis end labels, 3 significant digits, expanded until the two ends read differently
        lo_txt, hi_txt = numfmt.fmt_many([lo_lab, hi_lab], policy=AXIS_POLICY)
        qp.drawText(QRectF(0, self._plot_rect.top() - 6, 56, 14), Qt.AlignRight, hi_txt)
        qp.drawText(QRectF(0, self._plot_rect.bottom() - 8, 56, 14), Qt.AlignRight, lo_txt)
        getattr(self, f"_draw_{p['type']}")(qp, p)
        qp.setPen(QColor("#555"))
        qp.drawText(QRectF(0, self.height() - 34, self.width(), 30), Qt.AlignCenter | Qt.TextWordWrap,
                    f"Scale: {p['scale']}  ·  Interval: {p['interval']}")

    def _dot(self, qp: QPainter, x: float, y: float, mark: str, color: str = "#2b5d8c") -> None:
        if not (_finite(x) and _finite(y)) or (self.panel.get("log") and y <= 0):
            return
        px, py = self.to_px(x, y)
        qp.setPen(Qt.NoPen)
        qp.setBrush(QColor(color))
        s = self.point_size
        qp.drawEllipse(QPointF(px, py), s / 2, s / 2)
        self.marks.append((mark, (x, y), (px, py)))

    def _vline_ci(self, qp: QPainter, x: float, lo: Any, hi: Any) -> None:
        if not self.show_intervals:
            return
        r = self._plot_rect
        top = self.to_px(x, hi)[1] if _finite(hi) else r.top()             # an infinite bound is drawn open
        bot = self.to_px(x, lo)[1] if _finite(lo) else r.bottom()
        top, bot = max(top, r.top()), min(bot, r.bottom())                  # clipped to the plot area
        px = self.to_px(x, 1.0 if self.panel.get("log") else 0.0)[0]
        qp.setPen(QPen(QColor("#12263f"), 2))
        qp.drawLine(QPointF(px, top), QPointF(px, bot))
        self.marks.append(("interval", (x, lo, hi), (px, top, bot)))

    def _hline(self, qp: QPainter, y: float) -> None:
        if not _finite(y):
            return
        py = self.to_px(self._rng[0], y)[1]
        qp.setPen(QPen(QColor("#999"), 1, Qt.DashLine))
        qp.drawLine(QPointF(self._plot_rect.left(), py), QPointF(self._plot_rect.right(), py))
        self.marks.append(("reference", (y,), (py,)))

    def _draw_points_ci(self, qp, p) -> None:
        if self.show_raw and p.get("raw"):
            groups, ys = p["raw"]
            for gname, y in zip(groups, ys):
                if gname in p["x"]:
                    self._dot(qp, p["x"].index(gname) + 1, y, "raw", "#b8c4d2")
        for i, (y, lo, hi) in enumerate(zip(p["y"], p["lo"], p["hi"]), start=1):
            self._vline_ci(qp, i, lo, hi)
            self._dot(qp, i, y, "estimate")
        qp.setPen(QColor("#333"))
        for i, name in enumerate(p["x"], start=1):
            px = self.to_px(i, self._rng[2])[0]
            qp.drawText(QRectF(px - 60, self._plot_rect.bottom() + 2, 120, 14), Qt.AlignCenter, str(name))

    def _draw_forest(self, qp, p) -> None:
        self._hline(qp, p.get("null"))
        self._draw_points_ci(qp, {**p, "x": p["labels"], "raw": None})

    def _draw_estimate_ci(self, qp, p) -> None:
        self._hline(qp, p.get("null"))
        self._vline_ci(qp, 1, p.get("lo"), p.get("hi"))
        self._dot(qp, 1, p.get("y"), "estimate")

    def _draw_strip(self, qp, p) -> None:
        self._hline(qp, p.get("ref"))
        for y in p["y"]:
            self._dot(qp, 1, y, "raw", "#7a8ea8")

    def _draw_pairs(self, qp, p) -> None:
        qp.setPen(QPen(QColor("#b8c4d2"), 1))
        for a, b in zip(p["a"], p["b"]):
            if _finite(a) and _finite(b):
                qp.drawLine(QPointF(*self.to_px(1, a)), QPointF(*self.to_px(2, b)))
                self.marks.append(("pair", (a, b), (self.to_px(1, a), self.to_px(2, b))))

    def _draw_scatter(self, qp, p) -> None:
        if p.get("identity_line"):
            x0, x1 = self._rng[0], self._rng[1]
            qp.setPen(QPen(QColor("#999"), 1, Qt.DashLine))
            qp.drawLine(QPointF(*self.to_px(x0, x0)), QPointF(*self.to_px(x1, x1)))
        if p.get("hline") is not None:
            self._hline(qp, p["hline"])
        if self.show_raw:
            for x, y in zip(p["x"], p["y"]):
                self._dot(qp, x, y, "point")

    def _draw_line_band(self, qp, p) -> None:
        pts = [(x, y) for x, y in zip(p["x"], p["y"]) if _finite(x) and _finite(y)]
        if self.show_intervals:
            qp.setPen(QPen(QColor("#9bb7d4"), 1, Qt.DashLine))
            for arr in (p["lo"], p["hi"]):
                seg = [self.to_px(x, y) for x, y in zip(p["x"], arr) if _finite(x) and _finite(y)]
                for a, b in zip(seg, seg[1:]):
                    qp.drawLine(QPointF(*a), QPointF(*b))
            self.marks.append(("band", tuple(zip(p["x"], p["lo"], p["hi"])), ()))
        qp.setPen(QPen(QColor("#12263f"), 2))
        seg = [self.to_px(x, y) for x, y in pts]
        for a, b in zip(seg, seg[1:]):
            qp.drawLine(QPointF(*a), QPointF(*b))
        self.marks.append(("line", tuple(pts), tuple(seg)))


PALETTE = ("#12263f", "#b2182b", "#2e7d32", "#7a3e9d", "#b35c00", "#1f6f8b")


def _draw_interaction(self, qp, p) -> None:
    k = len(p["series"])
    for si, se in enumerate(p["series"]):
        off = (si - (k - 1) / 2) * 0.08
        col = PALETTE[si % len(PALETTE)]
        pts = []
        for i, (y, lo, hi) in enumerate(zip(se["y"], se["lo"], se["hi"]), start=1):
            if not _finite(y):
                continue
            self._vline_ci(qp, i + off, lo, hi)
            self._dot(qp, i + off, y, f"cell:{se['name']}", col)
            pts.append(self.to_px(i + off, y))
        qp.setPen(QPen(QColor(col), 1.5))
        for a, b in zip(pts, pts[1:]):
            qp.drawLine(QPointF(*a), QPointF(*b))
        if k > 1:
            qp.drawText(QRectF(self._plot_rect.right() - 160, self._plot_rect.top() + 4 + 14 * si, 156, 14),
                        Qt.AlignRight, str(se["name"]))
    qp.setPen(QColor("#333"))
    for i, name in enumerate(p["categories"], start=1):
        px = self.to_px(i, self._rng[2])[0]
        qp.drawText(QRectF(px - 60, self._plot_rect.bottom() + 2, 120, 14), Qt.AlignCenter, str(name))


def _draw_trajectories(self, qp, p) -> None:
    if self.show_raw:
        qp.setPen(QPen(QColor("#c8d0da"), 1))
        for pid, (rx, ry) in p["raw"].items():
            seg = [self.to_px(x, y) for x, y in sorted(zip(rx, ry)) if _finite(x) and _finite(y)]
            for a, b in zip(seg, seg[1:]):
                qp.drawLine(QPointF(*a), QPointF(*b))
            self.marks.append(("raw_trajectory", (pid, tuple(rx), tuple(ry)), tuple(seg)))
    for si, se in enumerate(p["series"]):
        col = PALETTE[si % len(PALETTE)]
        if self.show_intervals:
            qp.setPen(QPen(QColor(col), 1, Qt.DashLine))
            for arr in (se["lo"], se["hi"]):
                seg = [self.to_px(x, y) for x, y in zip(se["x"], arr) if _finite(x) and _finite(y)]
                for a, b in zip(seg, seg[1:]):
                    qp.drawLine(QPointF(*a), QPointF(*b))
            self.marks.append(("band", (se["name"], tuple(zip(se["x"], se["lo"], se["hi"]))), ()))
        qp.setPen(QPen(QColor(col), 2))
        pts = [(x, y) for x, y in zip(se["x"], se["y"]) if _finite(x) and _finite(y)]
        seg = [self.to_px(x, y) for x, y in pts]
        for a, b in zip(seg, seg[1:]):
            qp.drawLine(QPointF(*a), QPointF(*b))
        self.marks.append(("line", (se["name"], tuple(pts)), tuple(seg)))
        if len(p["series"]) > 1:
            qp.drawText(QRectF(self._plot_rect.right() - 160, self._plot_rect.top() + 4 + 14 * si, 156, 14),
                        Qt.AlignRight, str(se["name"]))


PlotCanvas._draw_interaction = _draw_interaction
PlotCanvas._draw_trajectories = _draw_trajectories


class PlotsDialog(QDialog):
    def __init__(self, result, parent: QWidget | None = None, on_studio=None):
        super().__init__(parent)
        self.result = result
        self.setWindowTitle(f"Plots — {result.title}")
        self.resize(820, 620)
        lay = QVBoxLayout(self)
        self.panels = std.panels(result)       # stored data only (B-07: no fit, no R)
        self.problems, self.checks = std.verify_report(result)
        top = QHBoxLayout()
        top.addWidget(QLabel("Plot:"))
        self.choice = QComboBox()
        for p in self.panels:
            self.choice.addItem(p["title"], p["id"])
        top.addWidget(self.choice, 1)
        self.size_box = QSpinBox()
        self.size_box.setRange(2, 14)
        self.size_box.setValue(4)
        self.raw_box = QCheckBox("Show points")
        self.raw_box.setChecked(True)
        self.ci_box = QCheckBox("Show intervals")
        self.ci_box.setChecked(True)
        for w in (QLabel("Point size:"), self.size_box, self.raw_box, self.ci_box):
            top.addWidget(w)
        lay.addLayout(top)
        self.canvas = PlotCanvas()
        lay.addWidget(self.canvas, 1)
        notes = std.unavailable(result) + [f"CHECK FAILED: {b}" for b in self.problems]
        done = [c for c in self.checks if not c.startswith("NOT checked")]
        missing = [c for c in self.checks if c.startswith("NOT checked")]
        checked = ("Checked against this result: " + "; ".join(done) + "." if done else
                   "No check against the result's tables was possible for this plot data.") + (
            " " + " ".join(m + "." for m in missing) if missing else "")
        self.note = QLabel("\n".join(notes + ([] if self.problems else [checked]))
                           + ("" if notes else "\nDrawn from the plot data stored with this fit (no refit)."))
        self.note.setObjectName("hint")
        self.note.setWordWrap(True)
        lay.addWidget(self.note)
        self.status = QLabel("")
        lay.addWidget(self.status)
        btns = QDialogButtonBox(QDialogButtonBox.Close)
        b = btns.addButton("Export PNG…", QDialogButtonBox.ActionRole)
        b.clicked.connect(lambda: self.export_png())
        b = btns.addButton("Export plot data (CSV)…", QDialogButtonBox.ActionRole)
        b.clicked.connect(lambda: self.export_data())
        if on_studio is not None:            # Milestone D: the same stored plot data in the Visualization Studio
            b = btns.addButton("Open in Visualization Studio", QDialogButtonBox.ActionRole)
            b.setToolTip("Customize, compare renderers and export (PNG / TIFF / SVG / PDF) the same stored numbers")
            b.clicked.connect(lambda: (on_studio(result), self.accept()))
        btns.rejected.connect(self.reject)
        lay.addWidget(btns)
        self.choice.currentIndexChanged.connect(self._show)
        self.size_box.valueChanged.connect(self._style)
        self.raw_box.toggled.connect(self._style)
        self.ci_box.toggled.connect(self._style)
        self._show()

    def panel(self) -> dict[str, Any] | None:
        i = self.choice.currentIndex()
        return self.panels[i] if 0 <= i < len(self.panels) else None

    def _show(self, *_) -> None:
        self.canvas.set_panel(self.panel())

    def _style(self, *_) -> None:        # presentation only: repaint the same stored data
        self.canvas.point_size = self.size_box.value()
        self.canvas.show_raw = self.raw_box.isChecked()
        self.canvas.show_intervals = self.ci_box.isChecked()
        self.canvas.update()

    def panel_csv(self) -> str:
        """The panel's stored numbers as a presentation CSV (EXT-A3-02: the shared spreadsheet-safe writer)."""
        p = self.panel()
        if p is None:
            return ""
        if isinstance(p.get("series"), list):
            rows = [["series", "x", "y", "lo", "hi"]]
            for se in p["series"]:
                xs = se.get("x") or p.get("categories") or []
                rows += [[se["name"], *row] for row in zip(xs, se["y"], se["lo"], se["hi"])]
            return csv_text(rows)
        if p.get("type") == "estimate_ci":      # scalars (AUD9-07a): one row
            return csv_text([["estimate", "lo", "hi", "null"],
                             [None if p.get(k) is None else float(p[k]) for k in ("y", "lo", "hi", "null")]])
        cols = [k for k in ("labels", "x", "y", "lo", "hi", "a", "b") if isinstance(p.get(k), list)]
        return csv_text([cols, *(list(row) for row in zip(*(p[k] for k in cols)))])

    def export_png(self, path: str | None = None) -> None:
        from PySide6.QtWidgets import QFileDialog

        if path is None:
            was_shown = self.window().isVisible()
            path, _ = QFileDialog.getSaveFileName(self, "Export plot", "plot.png", "PNG (*.png)")
            if not path:
                return
            if was_shown and not self.window().isVisible():     # beta.2: withdrawn (project switch) inside the dialog
                self.status.setText("Not exported: this window was closed (another project was opened) while the "
                                    "save dialog was open.")
                return
        ok = self.canvas.grab().save(path, "PNG")
        self.status.setText("Exported." if ok else "Not exported.")

    def export_data(self, path: str | None = None) -> None:
        from pathlib import Path

        from PySide6.QtWidgets import QFileDialog

        if path is None:
            was_shown = self.window().isVisible()
            path, _ = QFileDialog.getSaveFileName(self, "Export plot data", "plot_data.csv", "CSV (*.csv)")
            if not path:
                return
            if was_shown and not self.window().isVisible():     # beta.2: withdrawn (project switch) inside the dialog
                self.status.setText("Not exported: this window was closed (another project was opened) while the "
                                    "save dialog was open.")
                return
        try:
            Path(path).write_text(self.panel_csv(), encoding="utf-8", newline="")
        except OSError as e:
            self.status.setText(f"Not exported: {e}")
            return
        self.status.setText(f"Exported {Path(path).name}.")
