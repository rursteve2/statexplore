"""v1.6.0 Reliability workspace (workstream B): routes R01-R08 (analysis.reliability) and item screening R09.

Every refused configuration is shown with its stable id, reason and supported alternative (RefusalNote; nothing is
computed). Results are ordinary AnalysisResults added to the project (exact numbers, recorded script); the page captures
the project context at request time and drops stale completions (isolation.bound).
"""
from __future__ import annotations

import html
from typing import Any

from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDoubleSpinBox, QFormLayout, QGroupBox, QHBoxLayout, QLabel, QLineEdit, QPushButton,
    QSpinBox, QSplitter, QTextBrowser, QVBoxLayout, QWidget,
)

from ...analysis import reliability as REL
from ...analysis.framework import AnalysisInputError, run_analysis, validate
from ...core.refusals import Refused
from ..isolation import STALE_NOTE, bound, capture, live
from ..result_view import render
from ..state import AppState
from ..widgets.layout import section_scroll
from ..widgets.refusal_note import RefusalNote
from ..widgets.variable_selector import VariableSelector

INTRO = ("Reliability describes how consistently a set of items measures, in THIS sample and for THIS use. It is not "
         "validity and does not show that the items measure one thing (unidimensionality); there are no universal "
         "cutoffs. Intervals are method-specific (bootstrap with a recorded seed, or the Feldt F interval); refused "
         "configurations show their reason and a supported alternative.")


def option_widget(o) -> QWidget:
    if o.kind == "choice":
        w = QComboBox()
        for val, label in o.choices or []:
            w.addItem(label, val)
        w.setCurrentIndex(max(0, w.findData(o.default)))
    elif o.kind == "bool":
        w = QCheckBox()
        w.setChecked(bool(o.default))
    elif o.kind == "text":
        w = QLineEdit(str(o.default or ""))
    elif o.kind == "int":
        w = QSpinBox()
        w.setRange(int(o.min if o.min is not None else -10**6), int(o.max if o.max is not None else 2**31 - 1))
        w.setValue(int(o.default))
    else:
        w = QDoubleSpinBox()
        w.setDecimals(o.decimals)
        w.setRange(o.min if o.min is not None else -1e9, o.max if o.max is not None else 1e9)
        w.setSingleStep(0.01)
        w.setValue(float(o.default))
    return w


def widget_value(w: QWidget) -> Any:
    if isinstance(w, QComboBox):
        return w.currentData()
    if isinstance(w, QCheckBox):
        return w.isChecked()
    if isinstance(w, QLineEdit):
        return w.text()
    return w.value()


def refusal_html(rec: dict[str, Any]) -> str:
    return (f"<h3>Refused [{html.escape(rec['id'])}]</h3><p>{html.escape(rec['reason'])}"
            + (f" {html.escape(rec['detail'])}" if rec.get("detail") else "")
            + f"</p><p><b>Supported alternative:</b> {html.escape(rec['alternative'])}</p>"
            "<p>Nothing was computed.</p>")


class ReliabilityPage(QWidget):
    def __init__(self, state: AppState):
        super().__init__()
        self.state = state
        self.current = None
        self._ctx = None
        self.option_widgets: dict[str, QWidget] = {}
        left = QWidget()
        ll = QVBoxLayout(left)
        rbox = QGroupBox("Coefficient")
        rf = QFormLayout(rbox)
        self.route = QComboBox()
        self.route.setAccessibleName("Reliability coefficient")
        for spec in REL.specs():
            self.route.addItem(spec.label, spec.key)
        self.route.currentIndexChanged.connect(self._rebuild_options)
        rf.addRow("Route", self.route)
        self.cluster = QComboBox()
        self.cluster.setAccessibleName("Cluster variable")
        rf.addRow("Cluster (optional)", self.cluster)
        ll.addWidget(rbox)
        ibox = QGroupBox("Items (in the declared order; positions count from 1)")
        self.items = VariableSelector(max_height=240, orderable=True)
        QVBoxLayout(ibox).addWidget(self.items)
        ll.addWidget(ibox)
        self.obox = QGroupBox("Options")
        self.oform = QFormLayout(self.obox)
        ll.addWidget(self.obox)
        row = QHBoxLayout()
        self.run_btn = QPushButton("Run")
        self.run_btn.clicked.connect(self._run)
        self.screen_btn = QPushButton("Item screening")
        self.screen_btn.clicked.connect(self._screen)
        self.sparse = QSpinBox()
        self.sparse.setRange(0, 10**6)
        self.sparse.setValue(5)
        self.sparse.setAccessibleName("Sparse category threshold (descriptive)")
        row.addWidget(self.run_btn)
        row.addWidget(self.screen_btn)
        row.addWidget(QLabel("sparse if <"))
        row.addWidget(self.sparse)
        ll.addLayout(row)
        self.note = RefusalNote("Run")
        ll.addWidget(self.note)
        ll.addStretch()
        self.output = QTextBrowser()
        split = QSplitter()
        split.addWidget(section_scroll(left, 440))
        split.addWidget(self.output)
        split.setSizes([460, 900])
        lay = QVBoxLayout(self)
        t = QLabel("Reliability")
        t.setObjectName("pageTitle")
        lay.addWidget(t)
        intro = QLabel(INTRO)
        intro.setWordWrap(True)
        lay.addWidget(intro)
        lay.addWidget(split, 1)
        state.project_changed.connect(self._reload)
        state.project_changed.connect(self._clear)
        state.metadata_changed.connect(self._reload)
        state.busy_changed.connect(lambda b: self.run_btn.setEnabled(not b))
        self._rebuild_options()
        self._reload()

    # ---- state ---------------------------------------------------------------------------------------------------
    def _clear(self) -> None:
        self.current, self._ctx = None, None
        self.output.clear()
        self.note.reset()

    def _reload(self) -> None:
        ds = self.state.dataset
        keep = self.cluster.currentData()
        self.cluster.clear()
        self.cluster.addItem("(none)", None)
        names = list(ds.variables) if ds is not None else []
        for n in names:
            self.cluster.addItem(ds.var(n).display_name, n)
        self.cluster.setCurrentIndex(max(0, self.cluster.findData(keep)))
        self.items.set_variables(ds, names)

    def spec(self):
        from ...analysis.builders import BY_KEY

        return BY_KEY[self.route.currentData()]

    def _rebuild_options(self) -> None:
        while self.oform.rowCount():
            self.oform.removeRow(0)
        self.option_widgets = {}
        spec = self.spec()
        for o in spec.options:
            w = option_widget(o)
            w.setAccessibleName(o.label)
            self.option_widgets[o.key] = w
            self.oform.addRow(o.label, w)
        self.cluster.setEnabled(any(s.key == "cluster" for s in spec.slots))
        self.note.reset()

    def request(self) -> tuple[dict[str, list[str]], dict[str, Any]]:
        vars_ = {"items": self.items.selected()}
        if self.cluster.isEnabled() and self.cluster.currentData():
            vars_["cluster"] = [self.cluster.currentData()]
        return vars_, {k: widget_value(w) for k, w in self.option_widgets.items()}

    def _show_refusal(self, rec: dict[str, Any]) -> None:
        self.output.setHtml(refusal_html(rec))
        self.note.refuse(rec["id"], rec["reason"] + (f" {rec['detail']}" if rec.get("detail") else ""), self.run_btn,
                         key="route")

    # ---- run -----------------------------------------------------------------------------------------------------
    def _run(self) -> None:
        ds = self.state.dataset
        if ds is None:
            return
        spec = self.spec()
        vars_, opts = self.request()
        self.note.reset()
        try:
            validate(spec, ds, vars_, opts)
        except Refused as e:
            self._show_refusal(e.as_dict())
            return
        except AnalysisInputError as e:
            self.output.setHtml(f"<p>{html.escape(str(e))}</p>")
            return
        self.output.setHtml("<p>Running in R…</p>")
        ctx = capture(self.state)
        stale = lambda: self.output.setHtml(f"<p>{STALE_NOTE}</p>")  # noqa: E731
        self.state.run_r(lambda s: run_analysis(s, ds, spec, vars_, opts),
                         bound(self.state, ctx, lambda o: self._done(o, ctx), stale),
                         bound(self.state, ctx, lambda m: self.output.setHtml(
                             f"<p style='color:#c62828'>{html.escape(m)}</p>"), stale))

    def _done(self, out, ctx=None) -> None:
        result, artifacts = out
        self.state.add_result(result, artifacts)
        self.current, self._ctx = result, ctx if ctx is not None else capture(self.state)
        rec = result.values.get("refusal")
        if rec:
            self._show_refusal(rec)
            return
        render(self.output, result, artifacts)

    def _screen(self) -> None:
        from ...analysis.item_screening import screen

        ds = self.state.dataset
        items = self.items.selected()
        if ds is None or not items:
            self.output.setHtml("<p>Choose the items to screen.</p>")
            return
        res = screen(ds, items, sparse_threshold=self.sparse.value())
        self.state.add_result(res, {})
        self.current, self._ctx = res, capture(self.state)
        render(self.output, res, {})

    def shown(self) -> bool:
        return self.current is not None and live(self.state, self._ctx)
