"""Exploratory Data Analysis workspace: psych descriptives and basic plots."""
from __future__ import annotations

import html

from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QAbstractItemView, QComboBox, QDialog, QDialogButtonBox, QFormLayout, QGridLayout, QHBoxLayout, QLabel,
    QLineEdit, QListWidget, QListWidgetItem, QMessageBox, QPlainTextEdit, QPushButton, QTextBrowser,
    QSplitter, QTableView, QTabWidget, QVBoxLayout, QWidget,
)

from ...analysis import eda
from ...analysis.builders import BY_KEY
from ...analysis.framework import AnalysisInputError, run_analysis, validate
from ...analysis.measurement import TreatmentError, apply_treatments
from ...core.overview import suggest_plots
from ...core.schema import AnalysisResult, Status
from ...core.variables import Measure, Role, Storage
from ..isolation import STALE_NOTE, bound, capture, live
from ..models import FrameModel, NumericSortProxy, table_to_frame
from ..result_view import render
from ..state import AppState
from ..widgets.treatment_panel import TreatmentPanel
from ..widgets.variable_selector import VariableSelector
from ..teach_link import learn_button, result_request  # v1.5 Teaching Studio 2.0


def educational_from_script(script: str, dataset=None) -> str:
    """Generic educational view of an exact script (V134-014): the internal column aliases (v001 ...) are written as the
    original variable names and a header explains what the code does and that it is for reading, not for an exact
    re-run. Analyses with a dedicated educational generator pass their own text instead."""
    import re

    if not script:
        return ""
    body = script
    if dataset is not None:
        amap = {v.alias: v.name for v in dataset.variables.values() if getattr(v, "alias", None)}
        q = lambda n: n if re.match(r"^[A-Za-z.][A-Za-z0-9._]*$", n) else f"`{n}`"  # noqa: E731
        body = re.sub(r"\b(v\d{3,})\b", lambda m: q(amap[m.group(1)]) if m.group(1) in amap else m.group(1), body)
    head = ("# EDUCATIONAL VIEW - the analysis code with original variable names in place of StatExplore's internal\n"
            "# column aliases, for reading. Lines starting with sx_ are StatExplore helper functions defined at the top\n"
            "# (data loading, complete cases, identity checks). This view is DIDACTIC and may not run as is; use\n"
            "# 'Complete reproducible script' (or Save reproducibility bundle) for an exact, self-checking re-run.\n\n")
    return head + body


class RHighlighter:
    """Minimal R syntax highlighting for the code views (B-06): strings (with escapes) first, then comments only outside
    strings ('#' inside a string is text, AUD4B-17), numbers, keywords and pkg::."""

    def __new__(cls, document):
        import re

        from PySide6.QtGui import QColor, QFont, QSyntaxHighlighter, QTextCharFormat

        def fmt(color: str, bold: bool = False, italic: bool = False) -> QTextCharFormat:
            f = QTextCharFormat()
            f.setForeground(QColor(color))
            if bold:
                f.setFontWeight(QFont.Bold)
            f.setFontItalic(italic)
            return f

        keyword = (re.compile(r"\b(function|if|else|for|while|repeat|return|next|break|in|TRUE|FALSE|NULL|NA|NA_real_|"
                              r"NA_integer_|Inf|NaN)\b"), fmt("#7a3e9d", bold=True))
        pkg = (re.compile(r"\b[A-Za-z][A-Za-z0-9.]*::"), fmt("#1f6f8b"))
        number = (re.compile(r"\b\d+(\.\d+)?([eE][-+]?\d+)?L?\b"), fmt("#b35c00"))
        string_fmt, comment_fmt = fmt("#2e7d32"), fmt("#808080", italic=True)

        def spans(text: str, carry: int):
            """(strings, comment start, open quote at the end): a left-to-right scan; quotes ", ' and ` (backticked
            names may contain '#'); a string still open at the end of a line continues on the next (AUD4B-17)."""
            quotes = {1: '"', 2: "'", 3: "`"}
            strings, i, quote, start = [], 0, quotes.get(carry, ""), 0
            while i < len(text):
                ch = text[i]
                if quote:
                    if ch == "\\" and quote != "`":
                        i += 2
                        continue
                    if ch == quote:
                        strings.append((start, i + 1))
                        quote = ""
                elif ch in "\"'`":
                    quote, start = ch, i
                elif ch == "#":
                    return strings, i, 0
                i += 1
            if quote:
                strings.append((start, len(text)))
            return strings, None, {v: k for k, v in quotes.items()}.get(quote, 0)

        class _H(QSyntaxHighlighter):
            def highlightBlock(self, text: str) -> None:  # noqa: N802
                strings, comment, open_quote = spans(text, max(self.previousBlockState(), 0))
                self.setCurrentBlockState(open_quote)
                code_end = len(text) if comment is None else comment
                inside = lambda k: any(a <= k < b for a, b in strings)  # noqa: E731
                for rx, f in (number, keyword, pkg):
                    for m in rx.finditer(text, 0, code_end):
                        if not inside(m.start()):
                            self.setFormat(m.start(), m.end() - m.start(), f)
                for a2, b2 in strings:
                    self.setFormat(a2, b2 - a2, string_fmt)
                if comment is not None:
                    self.setFormat(comment, len(text) - comment, comment_fmt)

        return _H(document)


WITHDRAWN_CODE_NOTE = ("Nothing was saved: another project was opened while this code window was open (for example a "
                       "background import finished). Open the code again from the result in its own project.")


def _owner_state(w) -> AppState | None:
    """The AppState of the page that opened a code window (walks up the parents; None for a standalone dialog)."""
    while w is not None:
        st = getattr(w, "state", None)
        if st is not None and callable(getattr(st, "context", None)) and callable(getattr(st, "is_current", None)):
            return st
        w = w.parent() if callable(getattr(w, "parent", None)) else None
    return None


class CodeDialog(QDialog):
    """Shows the exact script the R worker executed for a result (§18)."""

    def __init__(self, result: AnalysisResult | None, parent: QWidget | None = None, *,
                 title: str = "", script: str = "", header: str = "", dataset=None, provenance: dict | None = None,
                 identity: dict | None = None, engine=None, expected: dict | None = None,
                 packages: list[str] | None = None, extra: dict | None = None, educational: str | None = None,
                 single_view: str | None = None, views: dict | None = None, project=None,
                 design: dict | None = None):
        super().__init__(parent)
        # beta.3 (B3-ISO-01): the project this code window belongs to; Save .R / Save bundle refuse after a switch
        # (a window opened while no project is open - e.g. a result shown on its own - is not bound to one)
        st = _owner_state(parent)
        self._state = st if st is not None and getattr(st, "project", None) is not None else None
        self._ctx = capture(self._state) if self._state is not None else None
        # v1.6.0 (OWN-160-10): 'Your analysis in R' of a Compare approaches result is written from the project's fits
        self._edu_project = project if project is not None else getattr(self._state, "project", None)
        if result is not None:
            title, script = result.title, result.script
            pk = ", ".join(f"{k} {v}" for k, v in result.engine.packages.items())
            header = f"Engine: {result.engine.version}\nPackages: {pk}"
        self.setWindowTitle(f"Code — {title}")
        self.resize(900, 650)
        lay = QVBoxLayout(self)
        lay.addWidget(QLabel(header))
        # V134-014 / B-06: the five code views (exact, educational, visualization, sensitivity, research design); a view
        # that does not apply is listed with its reason and shows no code (never fabricated)
        from PySide6.QtWidgets import QComboBox

        from ...export.code_views import VIEW_LABELS, VIEW_ORDER, View, result_views

        if views is None and not single_view:
            if result is not None:
                views = result_views(result, dataset, project, educational)
            else:
                views = {"complete": View(script) if script else View(reason="no script was recorded"),
                         "educational": View(educational or educational_from_script(script, dataset)),
                         "visualization": View(reason="no plot is drawn from this code"),
                         "sensitivity": View(reason="no explicit alternative fits were recorded for this code"),
                         "design": View(reason="not a research-design calculation")}
        self.views = views or {"complete": View(script)}
        self.scripts = {k: v.text for k, v in self.views.items() if v.available}
        self.mode = QComboBox()
        if single_view:   # one plain view (e.g. the Research Design script): no "exact; self-checking" claim (AUD4B-18)
            self.mode.addItem(single_view, "complete")
        else:
            for k in VIEW_ORDER:
                v = self.views.get(k) or View(reason="not available")
                self.mode.addItem(VIEW_LABELS[k] + ("" if v.available else "  — not available"), k)
                self.mode.setItemData(self.mode.count() - 1, v.reason or VIEW_LABELS[k], Qt.ToolTipRole)
            script = self.scripts.get(self.mode.currentData(), "")
        self.mode.setToolTip("Exact: the code StatExplore actually ran, with checks against the recorded results.\n"
                             "Educational: the same analysis written for reading and adapting, with original "
                             "variable names; it states what it simplifies.\nVisualization: the plots drawn from this "
                             "fit. Sensitivity: explicit alternative fits. Research design: power / sample size.\n"
                             "A view that does not apply says why.")
        lay.addWidget(self.mode)
        from ..widgets.refusal_note import RefusalNote

        # A08: a refused view / bundle is stated visibly with its stable id (not in a disabled button's tooltip only)
        self.view_note = RefusalNote("Code view", lead="Not available")
        lay.addWidget(self.view_note)
        text = QPlainTextEdit(script)
        text.setReadOnly(True)
        text.setLineWrapMode(QPlainTextEdit.NoWrap)
        text.setStyleSheet("font-family: Consolas, monospace;")
        from ..widgets.find_bar import FindBar

        self.highlighter = RHighlighter(text.document())
        self.find_bar = FindBar(text, self)
        lay.addWidget(self.find_bar)
        lay.addWidget(text)
        self.text = text
        btns = QDialogButtonBox(QDialogButtonBox.Close)
        copy = btns.addButton("Copy", QDialogButtonBox.ActionRole)
        self.copy_btn = copy
        self.copy_note = QLabel("")
        lay.addWidget(self.copy_note)
        copy.clicked.connect(self._copy)
        self.result = result
        find = btns.addButton("Find (Ctrl+F)", QDialogButtonBox.ActionRole)
        find.clicked.connect(self.find_bar.open)
        export_r = btns.addButton("Save as .R…", QDialogButtonBox.ActionRole)
        export_r.setToolTip("Save the code shown (this view only) as a plain .R file. For a self-checking runnable "
                            "folder with the data, use 'Save reproducibility bundle'.")
        export_r.clicked.connect(lambda: self._save_r())
        self.export_btn = export_r
        self.dataset = dataset
        self.bundle = {"provenance": provenance, "identity": identity, "engine": engine, "expected": expected,
                       "packages": packages, "extra": extra, "kind": result.kind if result is not None else None}
        if result is not None:                       # V133-EXP-01/03: a result carries its own identity and fit
            from ...export.exporters import fit_expectations

            vals = result.values
            self.bundle.update({k: v for k, v in {
                "provenance": vals.get("provenance"), "identity": vals.get("identity"), "engine": result.engine,
                "expected": fit_expectations(result),
                # the packages this analysis loaded (V133-EXP-04: shared helper text is not a dependency)
                "packages": sorted((getattr(result.engine, "packages", None) or {}).keys()) or None,
                "extra": {k2: vals.get(k2) for k2 in ("model_spec", "effective_spec", "fit_check", "spec_diff",
                                                      "identity_check", "diagnostics") if vals.get(k2) is not None}
            }.items() if self.bundle.get(k) is None})
        if dataset is not None:
            save = btns.addButton("Save reproducibility bundle…", QDialogButtonBox.ActionRole)
            save.setToolTip("Writes analysis.R, a manifest (versions, provenance, identity, expected results), a "
                            "README and - with your consent - analysis_data.csv (only the columns this script uses). "
                            "Relative paths: the folder can be moved and run with Rscript in a clean, offline R.")
            save.clicked.connect(self._save)
        btns.rejected.connect(self.reject)
        lay.addWidget(btns)
        self.bundle_note = RefusalNote("Save reproducibility bundle")
        lay.addWidget(self.bundle_note)
        self._save_btn = save if dataset is not None else None
        from ...export.exporters import code_refusal

        self._code_refusal = code_refusal(result.kind) if result is not None else ""
        if self._save_btn is not None and self._code_refusal:   # W1-AUD-06: disabled, with the registry's reason
            self._save_btn.setEnabled(False)
            self._save_btn.setToolTip(self._code_refusal)
        self.mode.currentIndexChanged.connect(self._mode_changed)
        self._mode_changed()
        if result is not None or design is not None:   # v1.5 (R01): educational modes in front of the exact views
            from ..edu_code_panel import install

            install(self, lay, design=design)

    def _mode_changed(self, *_) -> None:
        key = self.mode.currentData()
        view = self.views.get(key)
        self.text.setPlainText(self.scripts.get(key) or "")
        why = "" if key in self.scripts else (view.reason if view is not None and view.reason else "not available")
        self.view_note.reset()
        for b, tip in ((self.copy_btn, "Copy the whole view (select text and Ctrl+C for a part)"),
                       (self.export_btn, "Save the code shown (this view only) as a plain .R file. For a "
                                         "self-checking runnable folder with the data, use 'Save reproducibility "
                                         "bundle'.")):
            b.setEnabled(not why)
            b.setToolTip(f"Unavailable: {why}" if why else tip)
            if why:
                self.view_note.refuse("UI-CODE-VIEW", why, b)
        if self._save_btn is not None:     # a bundle holds the exact script, or the visualization built on it (AUD9-09)
            self._save_btn.setEnabled(key in ("complete", "visualization") and not self._code_refusal and not why)
            self.bundle_note.reset()
            self._save_btn.setAccessibleDescription("")
            if self._code_refusal:          # W1-AUD-06: the registry's reason, visible with its id
                self.bundle_note.refuse("UI-CODE-BUNDLE", self._code_refusal, self._save_btn)
            elif why:                        # the view's own reason is stated (with its id) on the line above
                self._save_btn.setAccessibleDescription(self.view_note.text())
            elif key not in ("complete", "visualization"):
                self.bundle_note.refuse("UI-CODE-BUNDLE-VIEW", "a reproducibility bundle holds the exact script (or the "
                                        "visualization built on it): choose the Exact or Visualization view",
                                        self._save_btn)

    def _save_r(self, path: str | None = None) -> None:
        from pathlib import Path

        from PySide6.QtWidgets import QFileDialog

        if self.mode.currentData() not in self.scripts:      # an unavailable view writes nothing
            self.copy_note.setText("Not saved: " + self.view_note.text())
            return
        if self._withdrawn():
            return
        if path is None:
            path, _ = QFileDialog.getSaveFileName(self, "Save R code", "analysis.R", "R script (*.R)")
            if not path or self._withdrawn():
                return
        if not str(path).lower().endswith(".r"):
            path = f"{path}.R"
        try:
            Path(path).write_text(self.text.toPlainText(), encoding="utf-8")
        except OSError as e:
            self.copy_note.setText(f"Not saved: {e}")
            return
        self.copy_note.setText(f"Saved {Path(path).name}.")

    def _withdrawn(self) -> bool:
        """beta.3 (B3-ISO-01): True (with a visible note, nothing written) when another project was opened while this
        modal code window or one of its save dialogs was open - e.g. a background import finished. Same rule as the
        withdrawn result windows (ISO-33): the previous project's script / data are not saved after a switch."""
        if self._state is None or live(self._state, self._ctx):
            return False
        self.copy_note.setText(WITHDRAWN_CODE_NOTE)
        from PySide6.QtWidgets import QMessageBox

        QMessageBox.information(self, "Save", WITHDRAWN_CODE_NOTE)
        return True

    def _copy(self) -> None:
        """Copy the whole script and say so (UI-41: reliable copy feedback)."""
        from PySide6.QtWidgets import QApplication

        if self.mode.currentData() not in self.scripts:
            self.copy_note.setText("Nothing copied: " + self.view_note.text())
            return
        txt = self.text.toPlainText()
        QApplication.clipboard().setText(txt)
        ok = QApplication.clipboard().text() == txt
        self.copy_note.setText(f"Copied {len(txt.splitlines()):,} lines to the clipboard." if ok else
                               "Copy failed: the clipboard did not accept the text (try again or use Save).")

    def _save(self) -> None:
        from pathlib import Path

        from PySide6.QtWidgets import QFileDialog, QMessageBox

        from ...export.exporters import write_portable

        if self._withdrawn():
            return
        data = self.dataset
        if self.result is not None:
            # AUD135-07: a stored result is reproduced only on the exact data it analysed (proven by the SHA-256 of
            # the input R read), never on whatever the project holds now
            import tempfile

            from ...export.historical import Unverified, resolve

            scratch = Path(tempfile.mkdtemp(prefix="sx_resolve_"))
            try:
                data = resolve(self.result, self.dataset, scratch)
            except Unverified as e:
                QMessageBox.warning(self, "Save", "No reproducibility bundle was written: " + str(e) + ".\n\nThe code "
                                    "shown here is the exact historical record (Copy still works). Run the analysis "
                                    "again for a new, separately labelled result that can be bundled.")
                return
            finally:
                import shutil

                shutil.rmtree(scratch, ignore_errors=True)
        folder = QFileDialog.getExistingDirectory(self, "Folder for the reproducibility bundle")
        if not folder or self._withdrawn():
            return
        ans = QMessageBox.question(self, "Include the data?",
                          "Include the analysis data in the bundle (only the columns this script uses)?\n\n"
                          "Yes: the bundle runs on its own. No (default): only the script, manifest and README are "
                          "written; the data file must be placed in the folder later and is checked by its SHA-256.",
                          QMessageBox.Yes | QMessageBox.No | QMessageBox.Cancel, QMessageBox.No)
        if ans == QMessageBox.Cancel or self._withdrawn():
            return
        try:
            key = self.mode.currentData() if self.mode.currentData() in ("complete", "visualization") else "complete"
            written = write_portable(self.scripts[key], Path(folder), data,
                                     include_data=ans == QMessageBox.Yes, **self.bundle)
        except Exception as e:  # file system errors are user-facing
            QMessageBox.warning(self, "Save", f"Could not save: {e}")
            return
        self.saved = written
        QMessageBox.information(self, "Save", f"Saved to the new folder {written[0].parent}:\n"
                                + "\n".join(p.name for p in written)
                                + ("\n\nThe data file holds only the analysis columns (internal names v001…). Treat it "
                                   "with the same care as the original data." if ans == QMessageBox.Yes else ""))


class ImageView(QLabel):
    """Shows a pixmap scaled to fit the available space (never upscaled past 100%)."""

    def __init__(self, text: str):
        super().__init__(text)
        self.setAlignment(Qt.AlignCenter)
        self.setMinimumSize(200, 150)
        self._pix: QPixmap | None = None

    def set_image(self, pix: QPixmap) -> None:
        self._pix = pix
        self._rescale()

    def resizeEvent(self, e) -> None:
        super().resizeEvent(e)
        self._rescale()

    def _rescale(self) -> None:
        if self._pix is None or self._pix.isNull():
            return
        w = min(self.width(), self._pix.width())
        h = min(self.height(), self._pix.height())
        self.setPixmap(self._pix.scaled(w, h, Qt.KeepAspectRatio, Qt.SmoothTransformation))


class EdaPage(QWidget):
    def __init__(self, state: AppState):
        super().__init__()
        self.state = state
        self.last_result: AnalysisResult | None = None

        # left: controls
        left = QWidget()
        ll = QVBoxLayout(left)
        ll.addWidget(QLabel("Variables (check in order: x, then y)"))
        self.selector = VariableSelector()
        self.selector.changed.connect(self._selection_changed)
        ll.addWidget(self.selector, 1)
        form = QFormLayout()
        self.group = QComboBox()
        self.kind = QComboBox()
        for key, label in eda.PLOT_KINDS.items():
            self.kind.addItem(label, key)
        self.title_edit = QLineEdit()
        self.title_edit.setPlaceholderText("(automatic)")
        self.method = QComboBox()
        self.method.addItem("Pearson", "pearson")
        self.method.addItem("Spearman (ordinal allowed)", "spearman")
        form.addRow("Group by", self.group)
        form.addRow("Plot type", self.kind)
        form.addRow("Title", self.title_edit)
        form.addRow("Correlation", self.method)
        ll.addLayout(form)
        self.treatment_panel = TreatmentPanel()
        ll.addWidget(self.treatment_panel)
        self.suggestion = QLabel()
        self.suggestion.setWordWrap(True)
        self.suggestion.setObjectName("hint")
        ll.addWidget(self.suggestion)
        grid = QGridLayout()
        self.plot_btn = QPushButton("Draw plot")
        self.plot_btn.clicked.connect(self._plot)
        self.desc_btn = QPushButton("Describe")
        self.desc_btn.setToolTip("Continuous: psych::describe. Categorical: frequency tables (no means).")
        self.desc_btn.clicked.connect(self._describe)
        self.freq_btn = QPushButton("Frequencies")
        self.freq_btn.setToolTip("Counts, %, valid %, missing, mode and number of categories")
        self.freq_btn.clicked.connect(self._frequencies)
        self.xtab_btn = QPushButton("Cross-tabulation")
        self.xtab_btn.setToolTip("Two categorical variables (or one + Group by): counts, row/column/total %, "
                                 "expected counts, chi-square with exact-test advice")
        self.xtab_btn.clicked.connect(self._crosstab)
        self.corr_btn = QPushButton("Correlation tests")
        self.corr_btn.setToolTip("psych::corr.test: r, n, raw and Holm-adjusted p (Spearman ranks ordinal categories)")
        self.corr_btn.clicked.connect(self._corr_tests)
        self.code_btn = QPushButton("View Code")
        self.code_btn.setEnabled(False)
        self.code_btn.clicked.connect(self._view_code)
        for i, b in enumerate((self.plot_btn, self.desc_btn, self.freq_btn, self.xtab_btn, self.corr_btn, self.code_btn)):
            grid.addWidget(b, i // 3, i % 3)
        ll.addLayout(grid)
        self.learn_btn = learn_button(self, "Exploratory Data Analysis", lambda: result_request(
            self, "Exploratory Data Analysis", self.last_result, getattr(self, "_ctx", None)), ["eda:describe"])
        ll.addWidget(self.learn_btn)

        # right: output
        self.out_tabs = QTabWidget()
        self.image = ImageView("Plots appear here.")
        self.out_tabs.addTab(self.image, "Plot")
        self.desc_model = FrameModel()
        proxy = NumericSortProxy()
        proxy.setSourceModel(self.desc_model)
        proxy.setSortRole(Qt.UserRole)
        dv = QTableView()
        dv.setModel(proxy)
        dv.setSortingEnabled(True)
        dv.sortByColumn(-1, Qt.AscendingOrder)  # keep R's row order until the user sorts
        self.desc_note = QLabel()
        self.desc_note.setWordWrap(True)
        dw = QWidget()
        dl = QVBoxLayout(dw)
        dl.addWidget(dv)
        dl.addWidget(self.desc_note)
        self.out_tabs.addTab(dw, "Descriptives")
        self.result_view = QTextBrowser()
        self.out_tabs.addTab(self.result_view, "Tables && tests")
        self.corr_view = self.result_view
        self.messages = QLabel()
        self.messages.setWordWrap(True)
        self.messages.setTextInteractionFlags(Qt.TextSelectableByMouse)
        right = QWidget()
        rl = QVBoxLayout(right)
        rl.addWidget(self.out_tabs, 1)
        rl.addWidget(self.messages)

        split = QSplitter()
        split.addWidget(left)
        split.addWidget(right)
        split.setSizes([360, 800])
        lay = QVBoxLayout(self)
        t = QLabel("Exploratory Data Analysis")
        t.setObjectName("pageTitle")
        lay.addWidget(t)
        lay.addWidget(QLabel("Exploratory graphics describe associations only; they do not establish causal relationships."))
        lay.addWidget(split, 1)

        self.last_result = None
        self._ctx = None            # EXT-A7-03: the project the shown output belongs to
        state.project_changed.connect(self.reload)
        state.project_changed.connect(self._clear_output)
        state.metadata_changed.connect(self.reload)
        state.busy_changed.connect(self._busy)
        self.reload()

    def _clear_output(self) -> None:
        """EXT-A7-03: a project switch withdraws the previous project's plot, tables, messages and code."""
        self.last_result, self._ctx = None, None
        self.code_btn.setEnabled(False)
        self.image._pix = None
        self.image.clear()
        self.image.setText("Plots appear here.")
        import pandas as pd

        self.desc_model.set_frame(pd.DataFrame())
        self.desc_note.setText("")
        self.result_view.clear()
        self.messages.setText("")

    def _submit(self, job, done) -> None:
        """Run `job` in R; its completion is shown / recorded only while the requesting project is open."""
        ctx = capture(self.state)
        stale = lambda: self.messages.setText(STALE_NOTE)  # noqa: E731

        def accept(out) -> None:
            self._ctx = ctx
            done(out)

        self.state.run_r(job, bound(self.state, ctx, accept, stale), bound(self.state, ctx, self._error, stale))

    # ---- variable lists ---------------------------------------------
    def reload(self) -> None:
        ds = self.state.dataset
        self.group.clear()
        self.group.addItem("(none)", None)
        if ds is None:
            self.selector.set_variables(None, [], keep=False)
            return
        names = [v.name for v in ds.variables.values()
                 if v.role is not Role.EXCLUDED and v.storage is not Storage.DATETIME]
        self.selector.set_variables(ds, names, decorate=lambda n: f"  ·  {ds.var(n).measure.value}")
        for v in ds.variables.values():
            if v.is_categorical and len(ds.levels(v.name)) <= 30:
                self.group.addItem(v.display_name, v.name)

    def _selected(self) -> list[str]:
        """Checked variables in the order the user checked them (x, then y)."""
        return self.selector.selected()

    def _view(self):
        """The dataset with this page's "treat as continuous" choices applied (analysis only)."""
        return apply_treatments(self.state.dataset, self.treatment_panel.treatments())

    def _selection_changed(self) -> None:
        self.treatment_panel.set_variables(self.state.dataset, self._selected())
        self._update_suggestion()

    def _update_suggestion(self) -> None:
        ds = self.state.dataset
        names = self._selected()
        if ds is None or not names:
            self.suggestion.setText("")
            return
        try:
            view = self._view()
        except TreatmentError:
            view = ds
        measures = ["continuous" if not view.var(n).is_categorical else "categorical" for n in names]
        kinds = suggest_plots(measures)
        if len(names) == 2 and measures.count("categorical") == 1 and kinds:
            self.suggestion.setText("Suggested: boxplot or violin — select the continuous variable and "
                                    "set the categorical one as 'Group by'.")
        elif len(names) == 2 and measures.count("categorical") == 2:
            self.suggestion.setText("Two categorical variables: Cross-tabulation, or a clustered / stacked / mosaic "
                                    "plot of the first with the second as 'Group by'.")
        elif kinds:
            self.suggestion.setText("Suggested: " + ", ".join(eda.PLOT_KINDS[k] for k in kinds))
            idx = self.kind.findData(kinds[0])
            if idx >= 0:
                self.kind.setCurrentIndex(idx)
        else:
            self.suggestion.setText("")

    # ---- actions ----------------------------------------------------
    def _busy(self, busy: bool) -> None:
        for b in (self.plot_btn, self.desc_btn, self.freq_btn, self.xtab_btn, self.corr_btn):
            b.setEnabled(not busy)
        if busy:
            self.messages.setText("Running in R…")

    def _checked_view(self, title: str):
        try:
            return self._view()
        except TreatmentError as e:
            QMessageBox.information(self, title, str(e))
            return None

    def _plot(self) -> None:
        ds = self.state.dataset and self._checked_view("Plot")
        if ds is None:
            return
        names = self._selected()
        req = eda.PlotRequest(kind=self.kind.currentData(), variables=names,
                              group=self.group.currentData(), title=self.title_edit.text().strip())
        # Box/violin of one continuous variable selected with a categorical one: use it as group.
        if req.kind in ("boxplot", "violin") and len(names) == 2 and req.group is None:
            cats = [n for n in names if ds.var(n).is_categorical]
            if len(cats) == 1:
                req.group = cats[0]
                req.variables = [n for n in names if n != cats[0]]
        # Grouped categorical plot of two checked categorical variables: the second is the group.
        if req.kind in eda.CATEGORICAL_PLOTS and len(names) == 2 and req.group is None:
            req.variables, req.group = names[:1], names[1]
        try:
            eda._validate_plot(ds, req)
        except eda.AnalysisInputError as e:
            QMessageBox.information(self, "Plot", str(e))
            return
        self._submit(lambda s: eda.plot(s, ds, req), self._plot_done)

    def _plot_done(self, out) -> None:
        result, artifacts = out
        self.state.add_result(result, artifacts)
        self._show_result(result)
        if result.plots:
            pix = QPixmap()
            pix.loadFromData(artifacts[result.plots[0]])
            self.image.set_image(pix)
            self.out_tabs.setCurrentIndex(0)

    def _describe(self) -> None:
        ds = self.state.dataset and self._checked_view("Describe")
        if ds is None:
            return
        names = [n for n in self._selected() if not ds.var(n).is_categorical]
        cats = [n for n in self._selected() if ds.var(n).is_categorical]
        group = self.group.currentData()
        if not names and not cats:
            QMessageBox.information(self, "Describe", "Check at least one variable.")
            return
        if names:
            self._submit(lambda s: eda.describe(s, ds, names, group), self._describe_done)
        if cats:
            self._submit(lambda s: eda.frequencies(s, ds, cats), self._tables_done)

    def _frequencies(self) -> None:
        ds = self.state.dataset and self._checked_view("Frequencies")
        if ds is None:
            return
        cats = [n for n in self._selected() if ds.var(n).is_categorical]
        if not cats:
            QMessageBox.information(self, "Frequencies", "Check at least one categorical (nominal, ordinal or "
                                    "binary) variable.")
            return
        self._submit(lambda s: eda.frequencies(s, ds, cats), self._tables_done)

    def _crosstab(self) -> None:
        ds = self.state.dataset and self._checked_view("Cross-tabulation")
        if ds is None:
            return
        cats = [n for n in self._selected() if ds.var(n).is_categorical]
        if len(cats) == 1 and self.group.currentData() and self.group.currentData() != cats[0]:
            cats.append(self.group.currentData())
        if len(cats) != 2:
            QMessageBox.information(self, "Cross-tabulation", "Check exactly two categorical variables (rows, then "
                                    "columns), or one plus a 'Group by' variable.")
            return
        self._submit(lambda s: eda.crosstab(s, ds, cats[0], cats[1]), self._tables_done)

    def _corr_tests(self) -> None:
        ds = self.state.dataset and self._checked_view("Correlation tests")
        if ds is None:
            return
        method = self.method.currentData()
        names = [n for n in self._selected() if not ds.var(n).is_categorical
                 or (method == "spearman" and ds.var(n).measure is Measure.ORDINAL)
                 or (method == "pearson" and ds.var(n).measure is Measure.ORDINAL)]
        spec = BY_KEY["cor_matrix"]
        opts = {"method": method}
        treatments = self.treatment_panel.treatments()
        try:
            validate(spec, ds, {"variables": names}, opts)
        except AnalysisInputError as e:
            QMessageBox.information(self, "Correlation tests", str(e))
            return
        base = self.state.dataset
        self._submit(lambda s: run_analysis(s, base, spec, {"variables": names}, opts, treatments=treatments),
                     self._corr_done)

    def _corr_done(self, out) -> None:
        result, artifacts = out
        self.state.add_result(result, artifacts)
        self._show_result(result)
        render(self.result_view, result, artifacts)
        self.out_tabs.setCurrentIndex(2)

    def _tables_done(self, result: AnalysisResult) -> None:
        self.state.add_result(result, {})
        self._show_result(result)
        render(self.result_view, result, {})
        self.out_tabs.setCurrentIndex(2)

    def _describe_done(self, result: AnalysisResult) -> None:
        self.state.add_result(result, {})
        self._show_result(result)
        if result.tables:
            t = result.tables[0]
            self.desc_model.set_frame(table_to_frame(t))
            self.desc_note.setText(t.notes)
            self.out_tabs.setCurrentIndex(1)

    def _show_result(self, result: AnalysisResult) -> None:
        self.last_result = result
        self.code_btn.setEnabled(True)
        parts = [f"<b>{html.escape(result.title)}</b> — status: {result.status.value}"]
        if result.n_used is not None:
            parts.append(f"n used = {result.n_used:,} ({html.escape(result.missing_data)})")
        elif result.missing_data:
            parts.append(html.escape(result.missing_data))
        parts.append(f"engine: {html.escape(result.engine.version)}")
        for t in result.inputs.get("treatments") or []:
            parts.append(f"<br><i>{html.escape(t.get('description', ''))}</i>")
        color = "#c62828" if result.status is Status.FAILED else "#8d6e00"
        msgs = "".join(f"<br><span style='color:{color}'>{html.escape(m)}</span>" for m in result.messages)
        self.messages.setText(" · ".join(parts) + msgs)

    def _view_code(self) -> None:
        if self.last_result and live(self.state, self._ctx):
            CodeDialog(self.last_result, self, dataset=self.state.dataset).exec()

    def _error(self, message: str) -> None:
        self.messages.setText(f"<span style='color:#c62828'>{html.escape(message)}</span>")
        QMessageBox.warning(self, "R engine", message)
