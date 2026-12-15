"""The three code modes of a result's code window (v1.5.0, contract 05 §1; R01, R03, R06).

`install(dialog, layout)` turns the existing code window (CodeDialog, unchanged inside) into three tabs:
  Your analysis in R (default)  - concise runnable workflow from the recorded analysis (export.edu_code.for_result)
  General template              - generic names and made-up example data (export.edu_code.template_for_method)
  Full reproducibility code     - the existing five exact / other views, exactly as before
Each educational tab shows the status and any differences ABOVE the code (before anything is copied or exported) and
offers Copy code, Save .R, Copy required packages, Explanation and - for the analysis tab - Export code / prepared
data (explicit consent; separate data and manifest; no data by default). There is deliberately no Run button and no
route into the R Console: StatExplore never executes educational code.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

from PySide6.QtWidgets import (QApplication, QHBoxLayout, QLabel, QMessageBox, QPlainTextEdit, QPushButton,
                               QTabWidget, QVBoxLayout, QWidget)

TAB_ANALYSIS = "Your analysis in R"
TAB_TEMPLATE = "General template"
TAB_FULL = "Full reproducibility code"
NO_EXECUTION_NOTE = ("Copy or export only: StatExplore never runs this code. Paste it into R / RStudio (with the "
                     "data file next to the script).")


class EduCodePanel(QWidget):
    def __init__(self, edu, dialog, *, exportable: bool, parent: QWidget | None = None):
        super().__init__(parent)
        from ..export.edu_code import NOT_AVAILABLE, STATUS_LABELS

        self.edu, self.dialog = edu, dialog
        lay = QVBoxLayout(self)
        self.status_label = QLabel()
        self.status_label.setWordWrap(True)
        self.status_label.setObjectName("hint")
        txt = f"<b>{STATUS_LABELS[edu.status]}.</b>"
        if edu.differences:
            txt += f" <b>Differences:</b> {_esc(edu.differences)}"
        if edu.status == NOT_AVAILABLE:
            txt += f" {_esc(edu.reason)}"
        elif edu.data_note:
            txt += f"<br>{_esc(edu.data_note)}"
        if edu.meta.get("omitted"):
            txt += f"<br>Not shown in this short code: {_esc(edu.meta['omitted'])}."
        self.status_label.setText(txt)
        lay.addWidget(self.status_label)
        self.text = QPlainTextEdit(edu.code)
        self.text.setReadOnly(True)
        self.text.setLineWrapMode(QPlainTextEdit.NoWrap)
        self.text.setStyleSheet("font-family: Consolas, monospace;")
        self.text.setAccessibleName("Educational R code")
        from .pages.eda import RHighlighter

        self.highlighter = RHighlighter(self.text.document())
        lay.addWidget(self.text, 1)
        self.explanation = QPlainTextEdit(edu.explanation_text())
        self.explanation.setReadOnly(True)
        self.explanation.setMaximumHeight(170)
        self.explanation.setVisible(False)
        lay.addWidget(self.explanation)
        row = QHBoxLayout()
        self.copy_btn = QPushButton("Copy code")
        self.save_btn = QPushButton("Save .R…")
        self.pkg_btn = QPushButton("Copy required packages")
        self.expl_btn = QPushButton("Explanation")
        self.expl_btn.setCheckable(True)
        self.export_btn = QPushButton("Export code + data…") if exportable else None
        for b in (self.copy_btn, self.save_btn, self.pkg_btn, self.expl_btn, self.export_btn):
            if b is not None:
                row.addWidget(b)
                b.setEnabled(edu.available)
        self.expl_btn.setEnabled(True)
        row.addStretch(1)
        lay.addLayout(row)
        self.note = QLabel(NO_EXECUTION_NOTE)
        self.note.setWordWrap(True)
        lay.addWidget(self.note)
        self.copy_btn.clicked.connect(self.copy_code)
        self.save_btn.clicked.connect(lambda: self.save_r())
        self.pkg_btn.clicked.connect(self.copy_packages)
        self.expl_btn.toggled.connect(self.explanation.setVisible)
        if self.export_btn is not None:
            self.export_btn.setToolTip("Writes a new folder with analysis.R and an input manifest; the prepared "
                                       "analysis data are added only if you consent (separate file, relative path).")
            self.export_btn.clicked.connect(lambda: self.export())

    # ---- actions (each refuses after a project switch, like the existing code window) ----
    def _withdrawn(self) -> bool:
        w = getattr(self.dialog, "_withdrawn", None)
        return bool(w()) if callable(w) else False

    def copy_code(self) -> None:
        if not self.edu.available:
            self.note.setText("Nothing copied: " + self.edu.reason)
            return
        QApplication.clipboard().setText(self.text.toPlainText())
        ok = QApplication.clipboard().text() == self.text.toPlainText()
        self.note.setText(f"Copied {len(self.edu.code.splitlines()):,} lines." if ok else "Copy failed.")

    def copy_packages(self) -> None:
        QApplication.clipboard().setText(self.edu.packages_text())
        self.note.setText("Copied the package list (install line as text; nothing is installed).")

    def save_r(self, path: str | None = None) -> Path | None:
        if not self.edu.available or self._withdrawn():
            return None
        if path is None:
            from PySide6.QtWidgets import QFileDialog

            path, _ = QFileDialog.getSaveFileName(self, "Save R code", "analysis.R", "R script (*.R)")
            if not path or self._withdrawn():
                return None
        p = Path(path if str(path).lower().endswith(".r") else f"{path}.R")
        try:
            p.write_bytes(self.text.toPlainText().encode("utf-8"))     # exactly the visible text, \n line ends
        except OSError as e:
            self.note.setText(f"Not saved: {e}")
            return None
        self.note.setText(f"Saved {p.name} (not run).")
        return p

    def export(self, folder: str | None = None, include_data: bool | None = None) -> Path | None:
        """Consent first (explicit choice, default = code only), then a new staged folder."""
        from ..export import edu_data
        from ..export.bundle import ExportError

        if not self.edu.available or self._withdrawn():
            return None
        if include_data is None:
            box = QMessageBox(self)
            box.setWindowTitle("Export educational R code")
            box.setText("Include the prepared analysis data (row-level values of the analysed variables) as a "
                        "separate CSV file?\n\nWithout data, the folder holds the script and an input manifest only.")
            yes = box.addButton("Include data (I consent)", QMessageBox.AcceptRole)
            no = box.addButton("Code and manifest only", QMessageBox.RejectRole)
            box.addButton(QMessageBox.Cancel)
            box.setDefaultButton(no)
            box.exec()
            if box.clickedButton() not in (yes, no) or self._withdrawn():
                return None
            include_data = box.clickedButton() is yes
        if folder is None:
            from PySide6.QtWidgets import QFileDialog

            folder = QFileDialog.getExistingDirectory(self, "Export into folder")
            if not folder or self._withdrawn():
                return None
        try:
            out = edu_data.export(self.edu, self.dialog.result, getattr(self.dialog, "dataset", None), folder,
                                  include_data=bool(include_data))
        except (ExportError, edu_data.PreparedDataError, OSError) as e:
            self.note.setText(f"Nothing exported: {e}")
            return None
        self.note.setText(f"Exported to {out.name}" + (" (with data)." if include_data else " (code only, no data)."))
        return out


def _esc(s: str) -> str:
    import html

    return html.escape(str(s))


def install(dialog: Any, layout: QVBoxLayout, *, design: dict | None = None) -> None:
    """Move the existing code-window content (everything after the header) into the 'Full reproducibility code' tab
    and add the two educational tabs in front of it; the educational analysis tab is the default."""
    from ..export.edu_code import for_result, template_for_method

    result = getattr(dialog, "result", None)
    if design is not None:
        edu = for_result(None, design=design)
        tid = {"one_t": "P01", "paired_t": "P02", "two_t": "P03", "one_prop": "P04", "two_prop": "P05",
               "correlation": "P06", "anova": "P07", "regression_overall": "P08", "regression_incremental": "P09",
               "chi_square": "P10"}.get((design.get("spec") or {}).get("design"), "P01")
    else:
        edu = for_result(result, project=getattr(dialog, "_edu_project", None))   # v1.6.0: Compare approaches
        from ..export.edu_code_routes import route_key, routes

        r = routes().get(route_key(result)) if result is not None else None
        tid = r.template if r is not None else ""
    tpl = template_for_method(tid) if tid else None
    full = QWidget()
    fl = QVBoxLayout(full)
    fl.setContentsMargins(0, 0, 0, 0)
    while layout.count() > 1:
        item = layout.takeAt(1)
        if item.widget() is not None:
            fl.addWidget(item.widget())
        elif item.layout() is not None:
            fl.addLayout(item.layout())
    tabs = QTabWidget()
    dialog.edu_panel = EduCodePanel(edu, dialog, exportable=design is None and result is not None)
    tabs.addTab(dialog.edu_panel, TAB_ANALYSIS)
    if tpl is not None:
        dialog.template_panel = EduCodePanel(tpl, dialog, exportable=False)
        tabs.addTab(dialog.template_panel, TAB_TEMPLATE)
    tabs.addTab(full, TAB_FULL)
    tabs.setCurrentIndex(0)
    dialog.code_tabs = tabs
    layout.addWidget(tabs, 1)
