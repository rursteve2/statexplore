"""The "CFA / SEM" workspace page (v1.7.0 group A interface, OWN-170-02): guided builder, editable diagram and
synchronized validated syntax over ONE shared model (SemController), with undo / redo, compare copies, the data
preflight, a background fit with cancel and the results shell. Registered through extensions/ws_sem_gui.py."""
from __future__ import annotations

import difflib
import html
from typing import Any

from PySide6.QtCore import Qt
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QComboBox, QHBoxLayout, QInputDialog, QLabel, QPushButton, QSplitter, QTabWidget, QTextBrowser, QVBoxLayout,
    QWidget,
)

from ...analysis.sem import report as RP
from ...analysis.sem.syntax import emit
from ..widgets.layout import section_scroll
from .builder import SemBuilder
from .controller import SemController
from .diagram import SemDiagram
from .preflight_panel import PreflightPanel
from .results import ResultsPanel
from .syntax_panel import SyntaxPanel, refusal_html

TITLE = "CFA / SEM"
INTRO = ("Confirmatory factor analysis and structural equation models (lavaan). Build the model in the guided builder, "
         "on the diagram or as syntax: all three edit the same model, and an edit that is refused leaves the previous "
         "model unchanged. Any change of the model or the data marks earlier results as previous results until you "
         "refit. Observational paths are associations, not proof of causation.")


def compare_html(ctl: SemController, a: Any, b: Any) -> str:
    if a is None or b is None:
        return "<p>Make a compare copy (or a second model) to compare two model versions.</p>"
    ds = ctl.dataset

    def fit_row(slot: Any) -> list[str]:
        st = slot.status(ds) if ds is not None else None
        res = ctl.result_of(slot)
        c = ((res.values or {}).get("sem") or {}) if res is not None else {}
        fit = c.get("fit") or (c.get("blocks") or {}).get("fit_basic") or {}
        keys = [k for k in ("chisq", "df", "pvalue", "cfi", "tli", "rmsea", "srmr", "aic", "bic") if k in fit]
        stats = ", ".join("pvalue < .001" if k == "pvalue" and isinstance(fit[k], (int, float)) and fit[k] < 0.001
                          else f"{k} {fit[k]:.4g}" if isinstance(fit[k], (int, float)) else f"{k} {fit[k]}"
                          for k in keys)                       # review F-12: never "pvalue 0"
        why = RP.not_interpretable(c) if c else ()
        if why:                    # v170/fix2 (review F-7): the verdict travels with the statistics
            stats = (f"{RP.NOT_INTERPRETABLE} (see Admissibility; diagnosis only, do not compare): "
                     + " ".join(why) + (" | " + stats if stats else ""))
        return [slot.name, slot.model.model_hash()[:12], st.state if st else "",
                stats if st is not None and st.current else "(no current fit)"]

    rows = [fit_row(a), fit_row(b)]
    head = "".join(f"<th>{h}</th>" for h in ("model", "hash", "fit state", "fit (current fits only)"))
    body = "".join("<tr>" + "".join(f"<td>{html.escape(str(c))}</td>" for c in r) + "</tr>" for r in rows)
    diff = list(difflib.unified_diff(emit(a.model).splitlines(), emit(b.model).splitlines(), a.name, b.name,
                                     lineterm=""))
    same = a.model.model_hash() == b.model.model_hash()
    return (f"<table border='1' cellspacing='0' cellpadding='3'><tr>{head}</tr>{body}</table>"
            + ("<p>The two versions define the same model.</p>" if same else "")
            + "<h3>Syntax difference</h3><pre>" + html.escape("\n".join(diff) or "(no difference in the syntax)")
            + "</pre><p class='note'>Fit statistics are compared only between current fits on the same data; a "
              "likelihood-ratio test of nested models is a separate analysis.</p>")


class SemPage(QWidget):
    def __init__(self, state: Any):
        super().__init__()
        self.state = state
        self.ctl = SemController(state)
        self.current = None          # the shown AnalysisResult (integration.ResultLinks)
        self._fit_note = ""          # a fit of another model version finished (review G-1)
        self._ctx = None
        lay = QVBoxLayout(self)
        t = QLabel(TITLE)
        t.setObjectName("pageTitle")
        lay.addWidget(t)
        intro = QLabel(INTRO)
        intro.setWordWrap(True)
        lay.addWidget(intro)
        # ---- model bar ----
        from ..widgets.layout import FlowLayout

        barw = QWidget()
        bar = FlowLayout(barw)               # wraps instead of widening the window (EXT-A5-05)
        bar.addWidget(QLabel("Model version"))
        self.slot_combo = QComboBox()
        self.slot_combo.setAccessibleName("Model version")
        self.slot_combo.setMinimumWidth(150)
        self.slot_combo.activated.connect(lambda _i: self.ctl.select(self.slot_combo.currentData()))
        bar.addWidget(self.slot_combo)
        self.btn: dict[str, QPushButton] = {}
        for key, text, fn in (("new", "New model", self.ctl.new_model), ("copy", "Compare copy", self.ctl.compare_copy),
                              ("rename", "Rename…", self._rename), ("undo", "Undo", self.ctl.undo),
                              ("redo", "Redo", self.ctl.redo), ("fit", "Fit model", self.fit),
                              ("cancel", "Cancel fit", self._cancel)):
            b = QPushButton(text)
            b.clicked.connect(lambda _c=False, f=fn: f())
            bar.addWidget(b)
            self.btn[key] = b
        self.btn["cancel"].setEnabled(False)
        self.btn["cancel"].setToolTip("Stop this page's running fit, invariance sequence or nested test; nothing is "
                                      "recorded for it and the previous result stays")
        lay.addWidget(barw)
        self.status = QLabel("")
        self.status.setWordWrap(True)
        self.status.setAccessibleName("Model status")
        lay.addWidget(self.status)
        self.refusal = QLabel("")
        self.refusal.setWordWrap(True)
        self.refusal.setAccessibleName("Last refused edit")
        lay.addWidget(self.refusal)
        # ---- panes ----
        self.builder = SemBuilder(self.ctl)
        self.syntax = SyntaxPanel(self.ctl)
        self.diagram = SemDiagram(self.ctl)
        self.preflight = PreflightPanel(self.ctl)
        self.results = ResultsPanel(self.ctl)
        self.compare_view = QTextBrowser()
        self.cmp_a, self.cmp_b = QComboBox(), QComboBox()
        for c, n in ((self.cmp_a, "Compare first model"), (self.cmp_b, "Compare second model")):
            c.setAccessibleName(n)
            c.activated.connect(lambda _i: self.refresh_compare())
        cmp = QWidget()
        cl = QVBoxLayout(cmp)
        cl.setContentsMargins(0, 0, 0, 0)
        crow = QHBoxLayout()
        crow.addWidget(self.cmp_a, 1)
        crow.addWidget(QLabel("vs"))
        crow.addWidget(self.cmp_b, 1)
        cl.addLayout(crow)
        cl.addWidget(self.compare_view, 1)
        # v170/integ: group B / C / D surfaces
        from .tools import BootstrapBox, InvariancePanel, MediationBox, NestedBox

        self.nested = NestedBox(self.ctl, self._compare_pair)
        cl.addWidget(self.nested)
        self.mediation = MediationBox(self.ctl)
        self.bootstrap = BootstrapBox(self.ctl)
        pw = QWidget()
        pl = QVBoxLayout(pw)
        pl.addWidget(self.mediation)
        pl.addWidget(self.bootstrap)
        pl.addStretch()
        self.invariance = InvariancePanel(self.ctl)
        self.left = QTabWidget()
        self.left.addTab(section_scroll(self.builder, 360), "Guided builder")
        self.left.addTab(self.syntax, "Syntax")
        self.left.addTab(section_scroll(pw, 300), "Mediation && bootstrap")
        self.right = QTabWidget()
        self.right.addTab(self.preflight, "Data preflight")
        self.right.addTab(self.results, "Results")
        self.right.addTab(cmp, "Compare")
        self.right.addTab(section_scroll(self.invariance, 300), "Invariance")
        self.split = QSplitter(Qt.Horizontal)
        self.split.addWidget(self.left)
        self.split.addWidget(self.diagram)
        self.split.addWidget(self.right)
        self.split.setSizes([420, 520, 560])
        lay.addWidget(self.split, 1)
        QShortcut(QKeySequence.Undo, self, activated=self.ctl.undo)
        QShortcut(QKeySequence.Redo, self, activated=self.ctl.redo)
        # ---- wiring ----
        c = self.ctl
        c.model_changed.connect(self._model_changed)
        c.refused.connect(self._refused)
        c.status_changed.connect(self._status_changed)
        c.slots_changed.connect(self._slots_changed)
        c.fit_started.connect(lambda: self.status.setText("Fitting in R… (Cancel fit stops it; nothing is recorded "
                                                          "for a cancelled fit)"))
        c.fit_finished.connect(self._fit_finished)
        c.fit_failed.connect(self._fit_failed)
        c.analysis_started.connect(lambda _k: self._update_buttons())
        c.analysis_finished.connect(lambda _k, _r: self._status_changed())
        c.analysis_failed.connect(self._analysis_failed)      # after the panels' own handlers (connected above)
        self.builder.apply_requested.connect(lambda m: self.ctl.apply(m, "builder"))
        self.diagram.message.connect(self.refusal.setText)
        state.project_changed.connect(self.builder.reload_dataset)
        state.metadata_changed.connect(self.builder.reload_dataset)
        state.metadata_changed.connect(self.preflight.refresh)
        state.r_busy_changed.connect(lambda _b: self._update_buttons())
        state.r_cancellable_changed.connect(lambda _c: self._stopping())      # "Stop R" in the main window
        self._slots_changed()
        self._model_changed("project")

    # ---- signals ---------------------------------------------------------------------------------------------------
    def _model_changed(self, source: str) -> None:
        self.refusal.setText("")
        self._fit_note = ""
        self.builder.model_changed(source)   # unapplied builder / syntax edits are kept and labelled
        self.syntax.model_changed(source)
        self.diagram.rebuild()
        if source != "diagram":                # a diagram edit keeps the user's zoom
            self.diagram.default_view()
        self.preflight.refresh()
        for w in (self.mediation, self.bootstrap, self.invariance):
            w.reload()
        if source in ("project", "select", "new", "modification"):
            self._show(self.ctl.result_of())
        self._slots_changed()
        self._update_buttons()

    def _refused(self, e: Any, source: str) -> None:
        self.refusal.setText(f"{html.escape(source.capitalize())} edit: " + refusal_html(e))
        if source == "syntax":
            self.syntax.show_refusal(e)
        self.diagram.rebuild()                # the diagram shows the unchanged model

    def _status_changed(self) -> None:
        st = self.ctl.status()
        m = self.ctl.model
        if m is None:
            self.status.setText("No model yet." if self.ctl.project is not None else "Open a dataset first.")
        else:
            txt = {"unfitted": "not fitted yet", "current": "fitted: the shown estimates are current",
                   "stale": "previous results — model or data changed: refit to update"}[st.state]
            self.status.setText(f"{self.ctl.slot.name} · model {m.model_hash()[:12]} · {txt}"
                                + (f" ({'; '.join(st.reasons)})" if st.reasons else "") + self._fit_note)
        if self.results.result is not None:
            self.results.refresh_status()
        for w in (self.invariance, self.nested):      # v170/fix2 (review F-9)
            w.refresh_status()
        self._update_buttons()
        self.refresh_compare()

    def _slots_changed(self) -> None:
        slots = self.ctl.slots()
        for combo in (self.slot_combo, self.cmp_a, self.cmp_b):
            keep = combo.currentData()
            combo.blockSignals(True)
            combo.clear()
            for s in slots:
                combo.addItem(s.name, s.id)
            if combo is self.slot_combo:
                if self.ctl.slot is None:
                    combo.addItem("(new model — not saved until valid)", None)
                combo.setCurrentIndex(max(0, combo.findData(self.ctl.slot.id if self.ctl.slot else None)))
            else:
                combo.setCurrentIndex(max(0, combo.findData(keep)))
            combo.blockSignals(False)
        if len(slots) >= 2 and self.cmp_a.currentData() == self.cmp_b.currentData():
            self.cmp_a.setCurrentIndex(max(0, len(slots) - 2))
            self.cmp_b.setCurrentIndex(len(slots) - 1)
        self.refresh_compare()

    def _update_buttons(self) -> None:
        busy = self.ctl.fitting
        has = self.ctl.slot is not None
        self.btn["undo"].setEnabled(self.ctl.can_undo() and not busy)
        self.btn["redo"].setEnabled(self.ctl.can_redo() and not busy)
        self.btn["copy"].setEnabled(has and not busy)       # no version switching while a fit runs (review G-1)
        self.btn["rename"].setEnabled(has and not busy)
        self.btn["new"].setEnabled(not busy)
        self.slot_combo.setEnabled(not busy)
        self.btn["fit"].setEnabled(has and self.ctl.dataset is not None and not busy)
        self.btn["cancel"].setEnabled(self.ctl.can_cancel())

    def _cancel(self) -> None:
        self.ctl.cancel()
        self._stopping()

    def _stopping(self) -> None:
        if self.ctl.stopping():
            self.status.setText("Stopping… nothing is recorded for the cancelled run.")
        self._update_buttons()

    # ---- actions ---------------------------------------------------------------------------------------------------
    def _rename(self) -> None:
        if self.ctl.slot is None:
            return
        name, ok = QInputDialog.getText(self, "Rename model", "Name", text=self.ctl.slot.name)
        if ok:
            self.ctl.rename(name)

    def fit(self) -> bool:
        ok = self.ctl.fit()
        self._update_buttons()
        return ok

    def _fit_finished(self, result: Any, recorded: bool, slot: Any = None) -> None:
        """A fit is shown only under the model version it was fitted for; another selected version keeps its own
        result (review G-1)."""
        if slot is None or slot is self.ctl.slot:
            self._show(result)
            self.right.setCurrentWidget(self.results)
            self._status_changed()
            return
        self._fit_note = f" — the fit of {slot.name!r} finished; it is shown when that version is selected."
        self._status_changed()

    def _fit_failed(self, msg: str) -> None:
        kept = " The previous result is unchanged and still current." if self.ctl.status().current else ""
        self.status.setText(f"Fit not completed: {msg}{kept}")
        self._update_buttons()

    def _analysis_failed(self, kind: str, msg: str) -> None:
        """The panel shows why its run did not complete; its previous result (labelled with its status) stays below."""
        self._status_changed()
        box = {"invariance": self.invariance, "nested": self.nested}.get(kind)
        if box is not None and box.result is not None and box._html:
            box.out.setText(f"<p><b>{html.escape(msg)}</b></p>" + box.out.text())

    def _show(self, result: Any) -> None:
        from ..isolation import capture

        self.current, self._ctx = result, capture(self.state)
        self.results.show_result(result)

    def _compare_pair(self) -> tuple[Any, Any]:
        st = self.ctl.store
        get = lambda sid: next((s for s in st.slots if s.id == sid), None) if st is not None else None  # noqa: E731
        return get(self.cmp_a.currentData()), get(self.cmp_b.currentData())

    def receive(self, target: dict) -> bool:
        """open_preconfigured hand-off (v170/integ): a model built elsewhere (the EFA -> CFA copy of the Factor
        Analysis page) becomes a NEW model version through the controller's validated path."""
        model = (target or {}).get("sem_model")
        if model is None:
            return False
        return self.ctl.new_version(model, (target or {}).get("name") or "CFA from EFA", "efa") is not None

    def refresh_compare(self) -> None:
        st = self.ctl.store
        get = lambda sid: next((s for s in st.slots if s.id == sid), None) if st is not None else None  # noqa: E731
        self.compare_view.setHtml(compare_html(self.ctl, get(self.cmp_a.currentData()), get(self.cmp_b.currentData())))
