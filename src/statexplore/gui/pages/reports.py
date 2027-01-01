"""Reports (§19): choose results and searches, formats, and a folder; export."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox, QFileDialog, QGroupBox, QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QMessageBox,
    QPlainTextEdit, QPushButton, QVBoxLayout, QWidget,
)

from ...export.exporters import FORMATS, export
from ..isolation import capture, live
from ..state import AppState


class ReportsPage(QWidget):
    def __init__(self, state: AppState):
        super().__init__()
        self.state = state
        lay = QVBoxLayout(self)
        t = QLabel("Reports")
        t.setObjectName("pageTitle")
        lay.addWidget(t)
        intro = QLabel("Every export goes to a NEW folder inside the folder you choose (nothing there is "
                       "overwritten). R format: one self-checking reproducibility bundle per analysis, written "
                       "only when the data that analysis read can be proven; the analysis data are included only "
                       "if you agree for this export. Python scripts re-run the R script and load its result. "
                       "Spreadsheet safety: text cells starting with = + - @ are stored as text in .xlsx and get a "
                       "leading apostrophe in CSV / copied text; the results themselves are unchanged.")
        intro.setWordWrap(True)
        lay.addWidget(intro)
        row = QHBoxLayout()
        rbox = QGroupBox("Analyses")
        rl = QVBoxLayout(rbox)
        self.results = QListWidget()
        rl.addWidget(self.results)
        sel = QHBoxLayout()
        for text, on in (("Select all", True), ("Select none", False)):
            b = QPushButton(text)
            b.clicked.connect(lambda _=False, v=on: self._check_all(self.results, v))
            sel.addWidget(b)
        sel.addStretch()
        rl.addLayout(sel)
        row.addWidget(rbox, 2)
        sbox = QGroupBox("Discovery searches (all attempts + settings)")
        sl = QVBoxLayout(sbox)
        self.searches = QListWidget()
        sl.addWidget(self.searches)
        row.addWidget(sbox, 1)
        lay.addLayout(row, 1)
        fbox = QGroupBox("Formats")
        from ..widgets.layout import FlowLayout

        fl = FlowLayout(fbox)          # EXT-A5-05: the format check boxes wrap in a narrow window
        self.formats: dict[str, QCheckBox] = {}
        for key, label in FORMATS.items():
            cb = QCheckBox(label)
            cb.setChecked(key in ("xlsx", "R"))
            self.formats[key] = cb
            fl.addWidget(cb)
        self.history = QCheckBox("Analysis history + variable change log")
        self.history.setChecked(True)
        fl.addWidget(self.history)
        lay.addWidget(fbox)
        go = QPushButton("Export to folder…")
        go.clicked.connect(self._export)
        lay.addWidget(go)
        self.log = QPlainTextEdit()
        self.log.setAccessibleName("Export log")
        self.log.setReadOnly(True)
        self.log.setMaximumHeight(160)
        lay.addWidget(self.log)
        state.project_changed.connect(self._reload)
        state.project_changed.connect(self.log.clear)      # EXT-A7-03: the previous project's export listing
        state.result_added.connect(lambda _r: self._reload())
        state.metadata_changed.connect(self._reload)      # v1.7.0: SEM current / previous marks follow data changes
        self._reload()

    @staticmethod
    def _check_all(lst: QListWidget, on: bool) -> None:
        for i in range(lst.count()):
            lst.item(i).setCheckState(Qt.Checked if on else Qt.Unchecked)

    @staticmethod
    def _checked(lst: QListWidget) -> list[str]:
        return [lst.item(i).data(Qt.UserRole) for i in range(lst.count()) if lst.item(i).checkState() == Qt.Checked]

    def showEvent(self, event) -> None:  # noqa: N802 - v1.7.0: SEM marks follow model edits made on other pages
        super().showEvent(event)
        self._reload()

    def _reload(self) -> None:
        keep_r, keep_s = set(self._checked(self.results)), set(self._checked(self.searches))
        self.results.clear()
        self.searches.clear()
        p = self.state.project
        if p is None:
            return
        for r in reversed(p.results):
            it = QListWidgetItem(f"{r.created_at} — {r.title} [{r.status.value}]" + _sem_mark(p, r) + _meta_mark(p, r) + _data_mark(p, r))
            it.setData(Qt.UserRole, r.id)
            it.setFlags(it.flags() | Qt.ItemIsUserCheckable)
            it.setCheckState(Qt.Checked if r.id in keep_r else Qt.Unchecked)
            self.results.addItem(it)
        for run in reversed(p.searches):
            it = QListWidgetItem(f"{run.created_at} — {run.total:,} candidates [{run.status}]")
            it.setData(Qt.UserRole, run.id)
            it.setFlags(it.flags() | Qt.ItemIsUserCheckable)
            it.setCheckState(Qt.Checked if run.id in keep_s else Qt.Unchecked)
            self.searches.addItem(it)

    def _export(self) -> None:
        p = self.state.project
        if p is None:
            return
        ctx = capture(self.state)
        rids, sids = self._checked(self.results), self._checked(self.searches)
        fmts = {k for k, cb in self.formats.items() if cb.isChecked()}
        if not rids and not sids and not self.history.isChecked():
            QMessageBox.information(self, "Reports", "Choose at least one analysis or search.")
            return
        folder = QFileDialog.getExistingDirectory(self, "Export folder")
        if not folder:
            return
        include_data = False
        if fmts & {"R", "py"} and rids:
            # AUD135-03: explicit, per-export consent for the analysis data (default: not included)
            ans = QMessageBox.question(self, "Include the data?",
                              "Include the analysis data in the reproducibility bundles (only the columns each "
                              "analysis uses)?\n\nYes: each bundle runs on its own. No (default): scripts, manifests "
                              "and README only; the data file must be placed next to a script later and is checked by "
                              "its SHA-256. Results and metadata are exported either way and are not anonymized.",
                              QMessageBox.Yes | QMessageBox.No | QMessageBox.Cancel, QMessageBox.No)
            if ans == QMessageBox.Cancel:
                return
            include_data = ans == QMessageBox.Yes
        if not live(self.state, ctx):       # EXT-A7-03: the project changed while a dialog was open: export nothing
            QMessageBox.information(self, "Reports", "The project changed during the export dialog; nothing was "
                                    "exported. Choose the analyses again.")
            return
        try:
            written = export(p, rids, Path(folder), fmts, sids, self.history.isChecked(), include_data=include_data)
        except Exception as e:  # surfaced to the user
            QMessageBox.warning(self, "Export failed", str(e))
            return
        target = written[-1].parent if written else Path(folder)
        refused = [w for w in written if w.name == "REPRODUCTION_UNAVAILABLE.txt"]
        self.log.setPlainText("\n".join(str(w) for w in written))
        QMessageBox.information(self, "Reports", f"Wrote {len(written)} file(s) to the new folder\n{target}"
                                + (f"\n\n{len(refused)} analysis(es) got no runnable reproduction: the data they analysed "
                                   "cannot be proven (see REPRODUCTION_UNAVAILABLE.txt in their folders)." if refused else ""))
        self.last_export = target


def _data_mark(project, r) -> str:
    """v1.9.0: the same mark for the analyses that record what they read, by the rule that also guards their export."""
    from ...core.data_used import problem

    why = problem(r, project.dataset)
    return f" — PREVIOUS result ({why}; not exportable as current)" if why else ""


def _meta_mark(project, r) -> str:
    """v1.8.0: the same mark for a meta-analysis, by the rule that also guards its export."""
    from ...analysis.meta import state as S

    c = r.values.get("meta") if isinstance(getattr(r, "values", None), dict) else None
    if c is None:
        return ""
    if S.readable(r):
        return " — CANNOT BE READ (damaged; not exportable)"
    if c.get("state") not in ("fitted", "single"):
        return ""
    st = S.result_status(r, getattr(project, "meta", None) or S.MetaStore(), project.dataset)
    return " — current" if st.current else " — PREVIOUS result (" + "; ".join(st.reasons) + "; not exportable as current)"


def _sem_mark(project, r) -> str:
    """v1.7.0 (review G-10): a fitted SEM result is marked current or previous (model / data changed after the fit);
    other results are listed unchanged. Export of a previous one is refused by exporters.export_guard."""
    from ...analysis.sem.state import SemStore, derived_stale_reasons, result_current

    store = getattr(project, "sem", None) or SemStore()
    if isinstance(getattr(r, "values", None), dict):       # v170/fix2 (review F-9): invariance / nested results too
        why = derived_stale_reasons(r, store, project.dataset)
        if why is not None:
            v = r.values.get("sem_invariance") or r.values.get("sem_nested") or {}
            if v.get("state") not in ("fitted", "computed"):
                return ""
            return " — current" if not why else " — PREVIOUS result (model or data changed; not exportable as current)"
    c = (r.values or {}).get("sem") if isinstance(getattr(r, "values", None), dict) else None
    if not isinstance(c, dict) or c.get("state") != "fitted":
        return ""
    st = result_current(r, store, project.dataset)
    if not st.current:
        return " — PREVIOUS result (model or data changed; not exportable as current)"
    from ...analysis.sem.report import NOT_INTERPRETABLE, not_interpretable

    return " — current SEM fit" + (f" ({NOT_INTERPRETABLE})" if not_interpretable(c) else "")


