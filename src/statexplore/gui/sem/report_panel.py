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

from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QComboBox, QFileDialog, QHBoxLayout, QLabel, QPushButton, QScrollArea, QTabWidget, QTextBrowser, QVBoxLayout,
    QWidget,
)

LEVEL_TEXT = {"beginner": "Beginner", "intermediate": "Intermediate (default)", "advanced": "Advanced"}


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
        self.diagram = QLabel("")
        self.diagram.setAlignment(Qt.AlignLeft | Qt.AlignTop)
        self.diagram.setAccessibleName("Path diagram")
        sc = QScrollArea()
        sc.setWidgetResizable(True)
        sc.setWidget(self.diagram)
        dl.addWidget(sc, 1)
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
            self.diagram.setPixmap(QPixmap())
            self.diagram.setText("No fitted result: there is no diagram to draw.")
            return
        from ...viz.sem_diagram import render_result

        try:
            self.png = render_result(self.result, self.ctl.project, "png",
                                     standardized=bool(self.diagram_kind.currentData()),
                                     group=int(self.diagram_group.currentData() or 1))
        except Exception as e:  # noqa: BLE001 - shown
            self.diagram.setPixmap(QPixmap())
            self.diagram.setText(f"The path diagram cannot be drawn for this result: {e}")
            return
        self._pm = QPixmap()
        self._pm.loadFromData(self.png, "PNG")
        self.diagram.setText("")
        self._fit_pixmap()

    def _fit_pixmap(self) -> None:
        """The diagram scaled to the tab width (the exported files keep the full resolution)."""
        pm = getattr(self, "_pm", None)
        if pm is None or pm.isNull():
            return
        w = max(320, self.width() - 40)
        self.diagram.setPixmap(pm.scaledToWidth(w, Qt.SmoothTransformation) if pm.width() > w else pm)

    def resizeEvent(self, ev) -> None:  # noqa: N802 - Qt override
        super().resizeEvent(ev)
        self._fit_pixmap()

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
