"""v1.6.0 Agreement workspace (workstream C): rater agreement, ICC and measurement error (routes A01-A09).

The integrator may embed this page as the Agreement tab of the Reliability & Agreement workspace; it is registered on
its own (extensions/ws_agreement GUI_PAGES) so the two workstreams never edit the same file.

Every refused configuration is shown with its stable id, reason and supported alternative (nothing is computed).
Results are ordinary AnalysisResults added to the project (exact numbers, recorded script); the page captures the
project context at request time and drops stale completions (isolation.bound). Plots are drawn from the result's stored
values only (viz.agreement_viz payloads); matrices are shown as shaded heat-map tables of the stored counts / kappas.
"""
from __future__ import annotations

import html
from typing import Any

from PySide6.QtCore import QPointF, QRectF
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDoubleSpinBox, QFormLayout, QGroupBox, QHBoxLayout, QLabel, QLineEdit, QPushButton,
    QSpinBox, QSplitter, QTabWidget, QTextBrowser, QVBoxLayout, QWidget,
)

from ...analysis import agreement as AG
from ...analysis.framework import AnalysisInputError, validate
from ...core import numfmt
from ..isolation import STALE_NOTE, bound, capture, live
from ..result_view import render
from ..state import AppState
from ..widgets.layout import section_scroll
from ..widgets.payload_canvas import PayloadCanvas, _fin
from ..widgets.refusal_note import RefusalNote
from ..widgets.variable_selector import VariableSelector

INTRO = ("Agreement asks whether raters or methods give the SAME values for the same subjects; reliability (ICC) asks "
         "how much of the variation is between subjects. Choose the design explicitly: chance-corrected agreement "
         "(kappa, Krippendorff, Gwet), concordance of rankings (Kendall's W), the ICC with its model, type, unit and "
         "rater universe, Bland-Altman limits of agreement, Lin's CCC and the SEM / MDC. There are no universal "
         "cut-offs (an ICC of .75 is not 'good' by itself). Refused configurations show their reason and a supported "
         "alternative.")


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
            + f"</p><p><b>Supported alternative:</b> {html.escape(rec['alternative'])}</p>")


def heat_table(title: str, rows: list[str], cols: list[str], values: list[list[Any]], *, lo: float = 0.0,
               hi: float | None = None, kind: str = "estimate") -> str:
    """A matrix as an HTML table whose cells are shaded by value (heat map); numbers through numfmt."""
    from ...viz.agreement_viz import heat_cells

    shade = heat_cells([[v if _fin(v) else None for v in r] for r in values], lo, hi)
    out = [f"<h4>{html.escape(title)}</h4><table cellspacing='0' cellpadding='4' style='border-collapse:collapse'>",
           "<tr><th></th>" + "".join(f"<th>{html.escape(c)}</th>" for c in cols) + "</tr>"]
    for rn, r, sh in zip(rows, values, shade):
        cells = []
        for v, f in zip(r, sh):
            bg = "#ffffff" if f is None else QColor.fromHsvF(0.58, 0.15 + 0.6 * f, 1.0 - 0.25 * f).name()
            txt = "" if not _fin(v) else (str(int(v)) if kind == "count" and float(v).is_integer() else numfmt.fmt_num(v))
            cells.append(f"<td style='background:{bg};border:1px solid #ccc;text-align:right'>{html.escape(txt)}</td>")
        out.append(f"<tr><th>{html.escape(rn)}</th>" + "".join(cells) + "</tr>")
    out.append("</table>")
    return "".join(out)


class AgreementCanvas(PayloadCanvas):
    """PayloadCanvas plus the two layer kinds agreement plots need: horizontal reference lines (bias, limits and their
    confidence bounds, dashed) and point ranges (ICC forms with intervals). Every mark is recorded in `marks`."""

    def _range(self, panel):
        x0, x1, y0, y1 = super()._range(panel)
        ys = [v for ly in self.payload.layers if ly.kind in ("hline", "pointrange") for c in ("y", "lo", "hi")
              for v in ly.rows.get(c, []) if _fin(v)]
        if ys:
            pad = (max(ys + [y1]) - min(ys + [y0])) * 0.05
            y0, y1 = min(ys + [y0]) - pad, max(ys + [y1]) + pad
        return x0, x1, y0, y1

    def _draw_panel(self, qp: QPainter, area: QRectF, panel: str, colour: dict) -> None:
        super()._draw_panel(qp, area, panel, colour)
        x0, x1, y0, y1 = self._range(panel)

        def X(v):
            return area.left() + (v - x0) / (x1 - x0) * area.width()

        def Y(v):
            return area.bottom() - (v - y0) / (y1 - y0) * area.height()
        for ly in self.payload.layers:
            if ly.kind == "hline":
                pen = QPen(QColor("#b03a48" if ly.role == "summary" else "#6b7a8f"), 2 if ly.role == "summary" else 1)
                if ly.role != "summary":
                    pen.setDashPattern([4, 3])
                qp.setPen(pen)
                for v in ly.rows.get("y", []):
                    if _fin(v):
                        qp.drawLine(QPointF(area.left(), Y(v)), QPointF(area.right(), Y(v)))
                        self.marks.append((ly.id, "hline", (v,)))
            elif ly.kind == "pointrange":
                qp.setPen(QPen(QColor("#1f5f99"), 2))
                for x, y, lo, hi in zip(ly.rows["x"], ly.rows["y"], ly.rows["lo"], ly.rows["hi"]):
                    if _fin(lo) and _fin(hi):
                        qp.drawLine(QPointF(X(x), Y(lo)), QPointF(X(x), Y(hi)))
                    if _fin(y):
                        qp.drawEllipse(QPointF(X(x), Y(y)), 3, 3)
                    self.marks.append((ly.id, "pointrange", (x, y, lo, hi)))


class AgreementPage(QWidget):
    def __init__(self, state: AppState):
        super().__init__()
        self.state = state
        self.current = None
        self._ctx = None
        self.option_widgets: dict[str, QWidget] = {}
        self.slot_widgets: dict[str, QWidget] = {}
        left = QWidget()
        ll = QVBoxLayout(left)
        rbox = QGroupBox("Analysis")
        rf = QFormLayout(rbox)
        self.route = QComboBox()
        self.route.setAccessibleName("Agreement analysis")
        for spec in AG.SPECS:
            self.route.addItem(spec.label, spec.key)
        self.route.currentIndexChanged.connect(self._rebuild)
        rf.addRow("Route", self.route)
        ll.addWidget(rbox)
        self.sbox = QGroupBox("Variables")
        self.sform = QFormLayout(self.sbox)
        ll.addWidget(self.sbox)
        self.obox = QGroupBox("Options")
        self.oform = QFormLayout(self.obox)
        ll.addWidget(self.obox)
        self.run_btn = QPushButton("Run")
        self.run_btn.clicked.connect(self._run)
        ll.addWidget(self.run_btn)
        self.note = RefusalNote("Run")
        ll.addWidget(self.note)
        ll.addStretch()
        self.output = QTextBrowser()
        self.tabs = QTabWidget()
        self.tabs.addTab(self.output, "Result")
        self.canvases: list[AgreementCanvas] = []
        self.matrices = QTextBrowser()
        self.tabs.addTab(self.matrices, "Matrices")
        split = QSplitter()
        split.addWidget(section_scroll(left, 440))
        split.addWidget(self.tabs)
        split.setSizes([460, 900])
        lay = QVBoxLayout(self)
        t = QLabel("Agreement")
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
        self._rebuild()

    # ---- state ---------------------------------------------------------------------------------------------------
    def _clear(self) -> None:
        self.current, self._ctx = None, None
        self.output.clear()
        self.matrices.clear()
        self._set_plots([])
        self.note.reset()

    def spec(self):
        return AG.BY_KEY[self.route.currentData()]

    def _rebuild(self) -> None:
        for form in (self.sform, self.oform):
            while form.rowCount():
                form.removeRow(0)
        self.option_widgets, self.slot_widgets = {}, {}
        spec = self.spec()
        for s in spec.slots:
            if s.max > 1:
                w = VariableSelector(max_height=200, orderable=True)
            else:
                w = QComboBox()
            w.setAccessibleName(s.label)
            self.slot_widgets[s.key] = w
            self.sform.addRow(s.label, w)
        for o in spec.options:
            w = option_widget(o)
            w.setAccessibleName(o.label)
            self.option_widgets[o.key] = w
            self.oform.addRow(o.label, w)
        self.note.reset()
        self._reload()

    def _reload(self) -> None:
        ds = self.state.dataset
        names = list(ds.variables) if ds is not None else []
        spec = self.spec()
        for s in spec.slots:
            w = self.slot_widgets[s.key]
            if isinstance(w, VariableSelector):
                w.set_variables(ds, names)
            else:
                keep = w.currentData()
                w.clear()
                if s.min == 0:
                    w.addItem("(none)", None)
                for n in names:
                    w.addItem(ds.var(n).display_name, n)
                w.setCurrentIndex(max(0, w.findData(keep)))

    def request(self) -> tuple[dict[str, list[str]], dict[str, Any]]:
        vars_: dict[str, list[str]] = {}
        for k, w in self.slot_widgets.items():
            if isinstance(w, VariableSelector):
                vars_[k] = w.selected()
            elif w.currentData():
                vars_[k] = [w.currentData()]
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
        except AG.AgreementRefusal as e:
            self._show_refusal(AG.refusal_record(e.refusal_id, e.detail))
            return
        except AnalysisInputError as e:
            self.output.setHtml(f"<p>{html.escape(str(e))}</p>")
            return
        self.output.setHtml("<p>Running in R…</p>")
        ctx = capture(self.state)
        stale = lambda: self.output.setHtml(f"<p>{STALE_NOTE}</p>")  # noqa: E731
        key = spec.key
        self.state.run_r(lambda s: AG.run(s, ds, key, vars_, opts),
                         bound(self.state, ctx, lambda o: self._done(o, ctx), stale),
                         bound(self.state, ctx, lambda m: self.output.setHtml(
                             f"<p style='color:#c62828'>{html.escape(m)}</p>"), stale))

    def _done(self, out, ctx=None) -> None:
        result, artifacts = out
        self.state.add_result(result, artifacts)
        self.show_result(result, artifacts, ctx)

    def show_result(self, result, artifacts=None, ctx=None) -> None:
        self.current, self._ctx = result, ctx if ctx is not None else capture(self.state)
        rec = result.values.get("refusal")
        render(self.output, result, artifacts or {})
        if rec:
            self.note.refuse(rec["id"], rec["reason"] + (f" {rec['detail']}" if rec.get("detail") else ""),
                             self.run_btn, key="route")
            self.output.setHtml(refusal_html(rec) + self.output.toHtml())
        self.matrices.setHtml(self.matrix_html(result))
        from ...viz.agreement_viz import payloads

        self._set_plots(payloads(result))

    def matrix_html(self, result) -> str:
        parts = []
        for t in result.tables:
            if t.name == "Confusion matrix":
                parts.append(heat_table(t.name, t.row_names or [str(i) for i in range(len(t.rows))], t.columns,
                                        t.rows, kind="count"))
            if t.name == "Coincidence matrix":
                parts.append(heat_table(t.name, t.row_names, t.columns, t.rows))
        ag = result.values.get("agreement") or {}
        pw = ag.get("pairwise")
        if isinstance(pw, list) and pw:
            raters = list(ag.get("raters") or [])
            idx = {r: i for i, r in enumerate(raters)}
            m: list[list[Any]] = [[1.0 if i == j else None for j in range(len(raters))] for i in range(len(raters))]
            for p in pw:
                i, j = idx.get(p.get("rater_1")), idx.get(p.get("rater_2"))
                if i is not None and j is not None:
                    m[i][j] = m[j][i] = p.get("kappa")
            parts.append(heat_table("Pairwise Cohen's kappa (heat map)", raters, raters, m, lo=-1.0, hi=1.0))
        return "".join(parts) or "<p>No matrix for this analysis.</p>"

    def _set_plots(self, payloads) -> None:
        while self.tabs.count() > 2:
            self.tabs.removeTab(2)
        self.canvases = []
        for p in payloads:
            c = AgreementCanvas(p.title)
            c.set_payload(p)
            self.canvases.append(c)
            self.tabs.addTab(c, p.title)

    def shown(self) -> bool:
        return self.current is not None and live(self.state, self._ctx)
