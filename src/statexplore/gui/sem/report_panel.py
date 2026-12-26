"""v1.7.0 integration: the result surfaces of the CFA / SEM page below the results header.

* Diagram: the publication path diagram of the shown result (viz.sem_diagram.render_result with the PROJECT, so a
  previous / not-interpretable result is captioned as such), unstandardized or standardized, per group.
* Explanation: report.explanation at Beginner, Intermediate (default) or Advanced level, with the project.
* Narrative: report.narrative with the project.
* R code: the five R views (export.code_views.result_views with the dataset and the project), "Save R code".
* Export publication...: export.sem_export.export_publication (a previous result is refused before anything is
  written).
Everything reads the stored result; nothing is refitted here.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QComboBox, QFileDialog, QGraphicsItem, QGraphicsScene, QGraphicsView, QHBoxLayout, QLabel, QPushButton, QTabWidget,
    QTextBrowser, QVBoxLayout, QWidget,
)

from .diagram import ZoomView, tool_button

MIN_PNG_SCALE = 0.38       # of the 200 dpi drawing: names and numbers are then still 7 px high (measured)
LEVEL_TEXT = {"beginner": "Beginner", "intermediate": "Intermediate (default)", "advanced": "Advanced"}


class PixmapItem(QGraphicsItem):
    """The drawing with half-size copies: painted from the copy nearest above the view's scale, so thin lines and small
    text stay smooth when the view is zoomed out."""

    def __init__(self) -> None:
        super().__init__()
        self.levels: list[QPixmap] = [QPixmap()]

    def set_pixmap(self, pm: QPixmap) -> None:
        self.prepareGeometryChange()
        self.levels = [pm]
        while self.levels[-1].width() > 600:
            last = self.levels[-1]
            self.levels.append(last.scaledToWidth(last.width() // 2, Qt.SmoothTransformation))
        self.update()

    def boundingRect(self) -> QRectF:  # noqa: N802
        return QRectF(self.levels[0].rect())

    def paint(self, p: Any, _opt: Any, _w: Any = None) -> None:
        full, s = self.levels[0], p.worldTransform().m11() * p.device().devicePixelRatioF()
        pm = next((x for x in reversed(self.levels) if x.width() >= s * full.width() * 0.999), full)
        if not full.isNull():
            p.drawPixmap(self.boundingRect(), pm, QRectF(pm.rect()))


class ReportTabs(QTabWidget):
    def __init__(self, controller: Any):
        super().__init__()
        self.ctl = controller
        self.result: Any = None
        self.setAccessibleName("SEM result views")
        self.setMinimumHeight(260)
        # diagram
        dw = QWidget()
        dl = QVBoxLayout(dw)
        row = QHBoxLayout()
        self.diagram_kind = QComboBox()
        self.diagram_kind.addItem("Unstandardized (estimate (SE))", False)
        self.diagram_kind.addItem("Standardized (std.all)", True)
        self.diagram_kind.setAccessibleName("Diagram solution")
        self.diagram_group = QComboBox()
        self.diagram_group.setAccessibleName("Diagram group")
        for c in (self.diagram_kind, self.diagram_group):
            c.currentIndexChanged.connect(lambda _i: self._draw())
            row.addWidget(c)
        row.addStretch()
        dl.addLayout(row)
        self.diagram = QLabel("")                    # why there is no diagram ("" when there is one)
        self.diagram.setWordWrap(True)
        dl.addWidget(self.diagram)
        self.pixmap = PixmapItem()
        scene = QGraphicsScene(self)
        scene.addItem(self.pixmap)
        self.diagram_view = ZoomView(scene, MIN_PNG_SCALE, page=True)      # as on the model diagram
        self.diagram_view.setAlignment(Qt.AlignLeft | Qt.AlignTop)
        self.diagram_view.setDragMode(QGraphicsView.ScrollHandDrag)
        self.diagram_view.setAccessibleName("Path diagram")
        self.view_buttons = {k: tool_button(text, fn, tip) for k, text, fn, tip in self.diagram_view.actions_spec()}
        row = QHBoxLayout()                          # an own row at the left: the panel can be wider than its pane
        for b in self.view_buttons.values():
            row.addWidget(b)
        row.addStretch()
        dl.addLayout(row)
        dl.addWidget(self.diagram_view, 1)
        self.addTab(dw, "Diagram")
        # explanation
        ew = QWidget()
        el = QVBoxLayout(ew)
        self.level = QComboBox()
        for k, t in LEVEL_TEXT.items():
            self.level.addItem(t, k)
        self.level.setCurrentIndex(1)                      # Intermediate is the default level
        self.level.setAccessibleName("Explanation level")
        self.level.currentIndexChanged.connect(lambda _i: self._explain())
        el.addWidget(self.level, 0, Qt.AlignLeft)
        self.explanation = QTextBrowser()
        self.explanation.setAccessibleName("Explanation")
        el.addWidget(self.explanation, 1)
        self.addTab(ew, "Explanation")
        self.narrative = QTextBrowser()
        self.narrative.setAccessibleName("Narrative")
        self.addTab(self.narrative, "Narrative")
        # R views
        rw = QWidget()
        rl = QVBoxLayout(rw)
        row = QHBoxLayout()
        self.view = QComboBox()
        self.view.setAccessibleName("R code view")
        self.view.currentIndexChanged.connect(lambda _i: self._show_view())
        self.save_code = QPushButton("Save R code…")
        self.save_code.clicked.connect(self._save_code_dialog)
        row.addWidget(self.view, 1)
        row.addWidget(self.save_code)
        rl.addLayout(row)
        self.code = QTextBrowser()
        self.code.setAccessibleName("R code")
        self.code.setLineWrapMode(QTextBrowser.NoWrap)
        rl.addWidget(self.code, 1)
        self.addTab(rw, "R code")
        self.views: dict[str, Any] = {}
        self.png: bytes = b""

    # ---- content --------------------------------------------------------------------------------------------------
    def show_result(self, result: Any) -> None:
        self.result = result
        c = ((getattr(result, "values", None) or {}).get("sem") or {}) if result is not None else {}
        fitted = c.get("state") == "fitted"
        self.diagram_group.blockSignals(True)
        self.diagram_group.clear()
        if fitted:
            from ...viz.sem_diagram import groups

            try:
                for g, lab in groups(c):
                    self.diagram_group.addItem(f"group {lab}" if lab else "all cases", g)
            except Exception:  # noqa: BLE001 - a contract that cannot be laid out shows the reason in _draw
                self.diagram_group.addItem("all cases", 1)
        self.diagram_group.blockSignals(False)
        self.diagram_group.setVisible(self.diagram_group.count() > 1)
        self._draw()
        self._explain()
        self._narrate()
        self._load_views()

    def _draw(self) -> None:
        self.png = b""
        c = ((getattr(self.result, "values", None) or {}).get("sem") or {}) if self.result is not None else {}
        if c.get("state") != "fitted":
            self._show_pixmap(QPixmap())
            self.diagram.setText("No fitted result: there is no diagram to draw.")
            return
        from ...viz.sem_diagram import render_result

        try:
            self.png = render_result(self.result, self.ctl.project, "png",
                                     standardized=bool(self.diagram_kind.currentData()),
                                     group=int(self.diagram_group.currentData() or 1))
        except Exception as e:  # noqa: BLE001 - shown
            self._show_pixmap(QPixmap())
            self.diagram.setText(f"The path diagram cannot be drawn for this result: {e}")
            return
        pm = QPixmap()
        pm.loadFromData(self.png, "PNG")
        self.diagram.setText("The diagram is too large to be shown here: use Export publication." if pm.isNull() else "")
        self._show_pixmap(pm)

    def _show_pixmap(self, pm: QPixmap) -> None:
        self.pixmap.set_pixmap(pm)
        self.diagram.setVisible(pm.isNull())
        self.diagram_view.setVisible(not pm.isNull())
        self.diagram_view.setSceneRect(self.pixmap.boundingRect())
        if not pm.isNull():
            self.diagram_view.default_view()

    def explanation_text(self, level: str | None = None) -> str:
        from ...analysis.sem import report as RP

        if self.result is None:
            return ""
        return RP.explanation(self.result, level or self.level.currentData(), self.ctl.project)

    def _explain(self) -> None:
        try:
            self.explanation.setMarkdown(self.explanation_text() if self.result is not None else
                                         "Fit the model to see the explanation of its result.")
        except Exception as e:  # noqa: BLE001
            self.explanation.setPlainText(f"The explanation is not available: {e}")

    def narrative_text(self) -> str:
        from ...analysis.sem import report as RP

        return RP.narrative(self.result, self.ctl.project) if self.result is not None else ""

    def _narrate(self) -> None:
        try:
            self.narrative.setMarkdown(self.narrative_text() or "No result yet.")
        except Exception as e:  # noqa: BLE001
            self.narrative.setPlainText(f"The narrative is not available: {e}")

    def _load_views(self) -> None:
        from ...export.code_views import VIEW_LABELS, result_views

        self.views = {}
        if self.result is not None:
            try:
                self.views = result_views(self.result, self.ctl.dataset, self.ctl.project)
            except Exception as e:  # noqa: BLE001
                from ...export.code_views import View

                self.views = {k: View(reason=f"not available: {e}") for k in VIEW_LABELS}
        keep = self.view.currentData()
        self.view.blockSignals(True)
        self.view.clear()
        for k, v in self.views.items():
            self.view.addItem(VIEW_LABELS.get(k, k) + ("" if v.available else "  (not available)"), k)
        self.view.setCurrentIndex(max(0, self.view.findData(keep)))
        self.view.blockSignals(False)
        self._show_view()

    def _show_view(self) -> None:
        v = self.views.get(self.view.currentData())
        if v is None:
            self.code.setPlainText("")
            self.save_code.setEnabled(False)
            return
        self.code.setPlainText(v.text if v.available else f"Not available: {v.reason}")
        self.save_code.setEnabled(v.available)

    def save_code_to(self, path: str | Path, key: str | None = None) -> Path:
        v = self.views[key or self.view.currentData()]
        if not v.available:
            raise ValueError(f"the view is not available: {v.reason}")
        from ...analysis.sem.rviews import neutral_data_path

        p = Path(path)
        p.write_text(neutral_data_path(v.text), encoding="utf-8")     # review F-11: no session temp path
        return p

    def _save_code_dialog(self) -> None:
        path, _ = QFileDialog.getSaveFileName(self, "Save R code", f"sem_{self.view.currentData()}.R", "R (*.R)")
        if path:
            self.save_code_to(path)
