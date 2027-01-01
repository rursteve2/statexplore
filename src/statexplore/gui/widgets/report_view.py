"""Teaching / report text of one result (B-05): level, reporting style and section; copy or export a section or the
whole text. The text is rendered on demand from the stored result (analysis.reporting): opening the dialog or changing
the level / style never runs R or refits anything. The chosen level and style are user preferences (QSettings)."""
from __future__ import annotations

import json

from PySide6.QtWidgets import (
    QComboBox, QDialog, QDialogButtonBox, QHBoxLayout, QLabel, QPlainTextEdit, QVBoxLayout, QWidget,
)

from ...analysis import reporting as rep

PREF_KEY = "teaching/report"
PREF_SCHEMA = "sx-report-prefs/1"


def load_prefs(settings) -> tuple[str, str]:
    try:
        doc = json.loads(settings.value(PREF_KEY, "") or "{}")
    except (TypeError, ValueError):
        doc = {}
    if not isinstance(doc, dict) or doc.get("schema") != PREF_SCHEMA:
        doc = {}
    level = doc.get("level") if doc.get("level") in rep.LEVELS else "intermediate"
    style = doc.get("style") if doc.get("style") in rep.STYLES else "apa"
    return level, style


def save_prefs(settings, level: str, style: str) -> None:
    settings.setValue(PREF_KEY, json.dumps({"schema": PREF_SCHEMA, "level": level, "style": style}))
    settings.sync()


class ReportDialog(QDialog):
    ALL = "All sections"

    def __init__(self, result, parent: QWidget | None = None, *, typed=None, dataset=None, settings=None):
        super().__init__(parent)
        from .find_bar import FindBar

        self.result, self.typed, self.dataset, self.settings = result, typed, dataset, settings
        self.setWindowTitle(f"Report — {result.title}")
        self.resize(900, 680)
        lay = QVBoxLayout(self)
        top = QHBoxLayout()
        self.level = QComboBox()
        for k in rep.LEVELS:
            self.level.addItem(rep.LEVEL_LABELS[k], k)
        self.style_box = QComboBox()
        for k in rep.STYLES:
            self.style_box.addItem(rep.STYLE_LABELS[k], k)
        self.section = QComboBox()
        level, style = load_prefs(settings) if settings is not None else ("intermediate", "apa")
        self.level.setCurrentIndex(self.level.findData(level))
        self.style_box.setCurrentIndex(self.style_box.findData(style))
        for label, w in (("Level:", self.level), ("Reporting style:", self.style_box), ("Section:", self.section)):
            top.addWidget(QLabel(label))
            top.addWidget(w)
        top.addStretch()
        lay.addLayout(top)
        note = QLabel("Generated offline from this result's stored values and the approved teaching library; the "
                      "same result always gives the same text. Every number is a value of the result tables.")
        note.setObjectName("hint")
        note.setWordWrap(True)
        lay.addWidget(note)
        self.text = QPlainTextEdit()
        self.text.setReadOnly(True)
        self.find_bar = FindBar(self.text, self)
        lay.addWidget(self.find_bar)
        lay.addWidget(self.text, 1)
        self.status = QLabel("")
        lay.addWidget(self.status)
        btns = QDialogButtonBox(QDialogButtonBox.Close)
        b = btns.addButton("Copy section", QDialogButtonBox.ActionRole)
        b.clicked.connect(lambda *_: self.copy())     # EXT-A6-01 class: `checked` must not become `whole`
        b = btns.addButton("Copy all", QDialogButtonBox.ActionRole)
        b.clicked.connect(lambda: self.copy(whole=True))
        b = btns.addButton("Export…", QDialogButtonBox.ActionRole)
        b.clicked.connect(lambda: self.export())
        b = btns.addButton("Find (Ctrl+F)", QDialogButtonBox.ActionRole)
        b.clicked.connect(self.find_bar.open)
        btns.rejected.connect(self.reject)
        lay.addWidget(btns)
        self.report: rep.Report | None = None
        self.level.currentIndexChanged.connect(self._rerender)
        self.style_box.currentIndexChanged.connect(self._rerender)
        self.section.currentIndexChanged.connect(self._show_section)
        self._rerender()
        from ...core import numfmt

        unsub = numfmt.subscribe(self._policy_changed)     # A11: the shown text follows the display precision
        self.destroyed.connect(lambda *_: unsub())
        self.finished.connect(lambda *_: unsub())

    def _policy_changed(self) -> None:
        try:
            self._rerender()
        except RuntimeError:           # the dialog is gone
            pass

    def _rerender(self, *_) -> None:
        keep = self.section.currentText()
        self.report = rep.render(self.result, self.level.currentData(), self.style_box.currentData(),
                                 typed=self.typed, dataset=self.dataset)
        if self.settings is not None:
            save_prefs(self.settings, self.level.currentData(), self.style_box.currentData())
        self.section.blockSignals(True)
        self.section.clear()
        self.section.addItem(self.ALL)
        for k in self.report.sections:
            self.section.addItem(k)
        i = self.section.findText(keep)
        self.section.setCurrentIndex(max(i, 0))
        self.section.blockSignals(False)
        self._show_section()

    def shown_text(self) -> str:
        if self.report is None:
            return ""
        k = self.section.currentText()
        return self.report.text() if k == self.ALL else self.report.sections.get(k, "")

    out_of_date = staticmethod(lambda: "")      # v1.9.0: set by the page; the reason why this result no longer describes the data

    def _refused(self) -> bool:
        why = self.out_of_date()
        if why:
            self.status.setText(f"Not copied or exported: this result is out of date: {why}.")
        return bool(why)

    def export_text(self) -> str:
        """The exported text: the same sections, rendered in the export profile (v1.6.0 INT-160-01: the X01 report
        profile by default; the v1.4 text only as the user's warned legacy choice, warning first; never the exact
        view)."""
        from ...core import numfmt

        with numfmt.export_profile() as warning:
            rep_x = rep.render(self.result, self.level.currentData(), self.style_box.currentData(),
                               typed=self.typed, dataset=self.dataset)
        k = self.section.currentText()
        body = rep_x.text() if k == self.ALL else f"{k}\n\n{rep_x.sections.get(k, '')}"
        return f"{warning}\n\n{body}" if warning else body

    def _show_section(self, *_) -> None:
        self.text.setPlainText(self.shown_text())
        self.status.setText(f"{self.report.words():,} words in all sections" if self.report else "")

    def copy(self, whole: bool = False) -> None:
        from PySide6.QtWidgets import QApplication

        if self._refused():
            return
        txt = self.report.text() if whole and self.report else self.shown_text()
        QApplication.clipboard().setText(txt)
        self.status.setText(f"Copied {len(txt.split()):,} words.")

    def export(self, path: str | None = None) -> None:
        from pathlib import Path

        from PySide6.QtWidgets import QFileDialog

        if self._refused():
            return
        if path is None:
            was_shown = self.window().isVisible()
            path, _ = QFileDialog.getSaveFileName(self, "Export report", "report.txt", "Text (*.txt);;Markdown (*.md)")
            if not path:
                return
            if was_shown and not self.window().isVisible():     # beta.2: withdrawn (project switch) inside the dialog
                self.status.setText("Not exported: this window was closed (another project was opened) while the "
                                    "save dialog was open.")
                return
        body = self.export_text()
        try:
            Path(path).write_text(body + "\n", encoding="utf-8")
        except OSError as e:
            self.status.setText(f"Not exported: {e}")
            return
        self.status.setText(f"Exported {Path(path).name}.")
