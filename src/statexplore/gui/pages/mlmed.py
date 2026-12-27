"""v1.6.0 Multilevel Mediation & Moderation workspace (workstream G; routes M01-M05, analysis.mlmed).

Left: the route (mediation / moderation), its variables and options (generated from the AnalysisSpec, so the page and
the Analysis Builder validate identically). Right: the result (exact tables, recorded script), a path diagram drawn
from the stored level-specific estimates, and an estimand table (level, estimand, estimate, interval, method,
clusters / observations, assumptions). Refused configurations show their id, reason and supported alternative and
nothing is computed. The page captures the project context at request time and drops stale completions.
"""
from __future__ import annotations

import html
from typing import Any

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDoubleSpinBox, QFormLayout, QGroupBox, QLabel, QLineEdit, QPushButton, QSpinBox,
    QSplitter, QTabWidget, QTextBrowser, QVBoxLayout, QWidget,
)

from ...analysis import mlmed as MED
from ...analysis.framework import AnalysisInputError, validate
from ...core import numfmt
from ...core.refusals import Refused
from ..isolation import STALE_NOTE, bound, capture, live
from ..result_view import render
from ..state import AppState
from ..widgets.layout import section_scroll
from ..widgets.variable_selector import VariableSelector

INTRO = ("Multilevel mediation splits X and M into within-cluster and between-cluster parts and reports a separate "
         "indirect effect at each level (a_w b_w within, a_b b_b between); a product that mixes levels is never formed. "
         "Random a / b paths use a joint (stacked) model because the average indirect effect includes Cov(a_j, b_j). "
         "Multilevel moderation shows conditional effects of X at declared moderator values. Without declared "
         "identification assumptions every estimate is an association, not a causal effect.")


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
            + (f": {html.escape(rec['detail'])}" if rec.get("detail") else "")
            + f"</p><p><b>Supported alternative:</b> {html.escape(rec['alternative'])}</p>")


def _f(x: Any) -> str:
    if isinstance(x, bool) or not isinstance(x, (int, float)):
        return "—"
    return numfmt.fmt_num(x)


def estimand_html(result) -> str:
    """The estimand table: one row per level-specific quantity with its interval and method, plus the sample and the
    assumptions (numbers through numfmt)."""
    if result is None:
        return ""
    if result.kind == MED.KIND_MED:
        mm = result.values.get("mlmed") or {}
        t = next((t for t in result.tables if t.name == "Level-specific indirect estimates"), None)
        if t is None:
            return "<p>No estimates.</p>"
        rows = "".join(
            "<tr>" + "".join(f"<td>{html.escape(str(v))}</td>" for v in (
                r[1], r[2], "" if r[3] is None else _f(r[3]), _f(r[4]), f"{_f(r[5])} to {_f(r[6])}", r[7])) + "</tr>"
            for r in t.rows)
        head = ("<tr><th>Level</th><th>Estimand</th><th>W</th><th>Estimate</th><th>Interval</th><th>Method</th></tr>")
        sample = (f"<p>{mm.get('n_obs')} observations in {mm.get('n_clusters')} clusters "
                  f"(cluster size {((mm.get('cluster_sizes') or {}).get('min'))}–"
                  f"{((mm.get('cluster_sizes') or {}).get('max'))}).</p>")
    else:
        t = next((t for t in result.tables if t.name.startswith("Conditional effects")), None)
        if t is None:
            return "<p>No estimates.</p>"
        rows = "".join("<tr>" + "".join(f"<td>{html.escape(x)}</td>" for x in (
            r[0], "" if r[1] is None else _f(r[1]), _f(r[2]), _f(r[3]), numfmt.fmt_p(r[6]) if isinstance(r[6], float)
            else "—")) + "</tr>" for r in t.rows)
        head = "<tr><th>Quantity</th><th>W</th><th>Estimate</th><th>SE</th><th>p</th></tr>"
        mo = result.values.get("moderation") or {}
        sample = f"<p>{result.n_used} observations; {html.escape(str(mo.get('kind', '')))} moderation.</p>"
    a = next((t for t in result.tables if t.name == "Assumptions"), None)
    assum = "" if a is None else "<h4>Assumptions</h4><ul>" + "".join(
        f"<li>{html.escape(r[1])} <i>({html.escape(r[2])})</i></li>" for r in a.rows) + "</ul>"
    return f"<table border='1' cellspacing='0' cellpadding='4'>{head}{rows}</table>{sample}{assum}"


class PathDiagram(QWidget):
    """X -> M -> Y path diagram per level (within / between) with the stored path estimates; a moderator W is drawn
    onto the moderated path. Every drawn label is recorded in `labels` (tests)."""

    def __init__(self):
        super().__init__()
        self.setAccessibleName("Path diagram")
        self.setMinimumSize(320, 260)      # fits a 1366 x 768 screen at 125 % (EXT-A5-05; labels scale with width)
        self.panels: list[dict[str, Any]] = []
        self.labels: list[tuple[str, str]] = []

    def set_result(self, result) -> None:
        self.panels = diagram_panels(result) if result is not None else []
        self.update()

    def paintEvent(self, _e) -> None:  # noqa: N802
        qp = QPainter(self)
        qp.setRenderHint(QPainter.Antialiasing)
        qp.fillRect(self.rect(), QColor("#ffffff"))
        self.labels = []
        if not self.panels:
            qp.setPen(QColor("#666666"))
            qp.drawText(self.rect(), Qt.AlignCenter, "Run a mediation analysis to see its path diagram.")
            return
        h = self.height() / len(self.panels)
        for i, p in enumerate(self.panels):
            self._panel(qp, QRectF(0, i * h, self.width(), h), p)

    def _panel(self, qp: QPainter, area: QRectF, p: dict[str, Any]) -> None:
        bw, bh = 70.0, 30.0
        X = QPointF(area.left() + 50, area.bottom() - 40)
        M = QPointF(area.center().x(), area.top() + 45)
        Y = QPointF(area.right() - 50, area.bottom() - 40)
        qp.setPen(QColor("#333333"))
        f = QFont(qp.font())
        f.setBold(True)
        qp.setFont(f)
        qp.drawText(QRectF(area.left() + 6, area.top() + 4, area.width(), 18), Qt.AlignLeft, p["title"])
        self.labels.append(("title", p["title"]))
        f.setBold(False)
        qp.setFont(f)
        for c, name in ((X, p["x"]), (M, p["m"]), (Y, p["y"])):
            qp.setPen(QPen(QColor("#1f5f99"), 2))
            qp.drawRect(QRectF(c.x() - bw / 2, c.y() - bh / 2, bw, bh))
            qp.setPen(QColor("#222222"))
            qp.drawText(QRectF(c.x() - bw / 2, c.y() - bh / 2, bw, bh), Qt.AlignCenter, name)
        for (s, t, key) in ((X, M, "a"), (M, Y, "b"), (X, Y, "c")):
            self._arrow(qp, s, t, bw, bh)
            mid = QPointF((s.x() + t.x()) / 2, (s.y() + t.y()) / 2)
            txt = f"{key if key != 'c' else chr(99) + chr(39)}{p.get('sfx', '')} = {_f(p.get(key))}"
            if key == "a":      # a / b labels end / start beside the M box (no overlap at the minimum width)
                r, al = QRectF(area.left(), mid.y() - 22, M.x() - bw / 2 - 4 - area.left(), 18), Qt.AlignRight
            elif key == "b":
                r, al = QRectF(M.x() + bw / 2 + 4, mid.y() - 22, area.right() - M.x() - bw / 2 - 4, 18), Qt.AlignLeft
            else:
                r, al = QRectF(mid.x() - 70, mid.y() + 4, 140, 18), Qt.AlignCenter
            qp.drawText(r, al | Qt.AlignVCenter, txt)
            self.labels.append((key, txt))
        if p.get("w"):
            tgt = {"a": QPointF((X.x() + M.x()) / 2, (X.y() + M.y()) / 2),
                   "b": QPointF((M.x() + Y.x()) / 2, (M.y() + Y.y()) / 2)}[p["w_on"]]
            W = QPointF(tgt.x() + (-60 if p["w_on"] == "a" else 60), area.top() + 30)
            qp.drawText(QRectF(W.x() - 40, W.y() - 18, 80, 16), Qt.AlignCenter, f"W: {p['w']}")
            qp.setPen(QPen(QColor("#b03a48"), 1.5, Qt.DashLine))
            qp.drawLine(W, tgt)
            self.labels.append(("w", p["w"]))
        qp.setPen(QColor("#222222"))
        ind = f"indirect{' at W = 0' if p.get('w') else ''} = {_f(p.get('ind'))}" + (f"  [{_f(p.get('lo'))}, {_f(p.get('hi'))}]" if p.get("lo") is not None
                                                  else "")
        qp.drawText(QRectF(area.left(), area.bottom() - 18, area.width(), 16), Qt.AlignCenter, ind)
        self.labels.append(("indirect", ind))

    @staticmethod
    def _arrow(qp: QPainter, s: QPointF, t: QPointF, bw: float, bh: float) -> None:
        import math
        dx, dy = t.x() - s.x(), t.y() - s.y()
        d = math.hypot(dx, dy) or 1.0
        ux, uy = dx / d, dy / d
        sh = min(bw / 2 / max(abs(ux), 1e-9), bh / 2 / max(abs(uy), 1e-9))
        a = QPointF(s.x() + ux * sh, s.y() + uy * sh)
        b = QPointF(t.x() - ux * sh, t.y() - uy * sh)
        qp.setPen(QPen(QColor("#444444"), 1.6))
        qp.drawLine(a, b)
        hx, hy = -uy, ux
        qp.setBrush(QColor("#444444"))
        qp.drawPolygon(QPolygonF([b, QPointF(b.x() - ux * 9 + hx * 4, b.y() - uy * 9 + hy * 4),
                                  QPointF(b.x() - ux * 9 - hx * 4, b.y() - uy * 9 - hy * 4)]))
        qp.setBrush(Qt.NoBrush)


def diagram_panels(result) -> list[dict[str, Any]]:
    """Panels (one per level) from the stored result: path estimates from the 'Path coefficients' table, indirect
    effects and intervals from the stored quantities."""
    if result is None or result.kind != MED.KIND_MED or result.values.get("refusal"):
        return []
    mm = result.values.get("mlmed") or {}
    t = next((t for t in result.tables if t.name == "Path coefficients"), None)
    if t is None:
        return []
    ci, ti, ei = t.columns.index("equation"), t.columns.index("term"), t.columns.index("estimate")
    coef = {(r[ci], r[ti]): r[ei] for r in t.rows}
    opts = (result.inputs or {}).get("options") or {}
    names = {k: (v[0]["name"] if isinstance(v, list) and v and isinstance(v[0], dict) else str(v))
             for k, v in ((result.inputs or {}).get("variables") or {}).items()}
    q, lo, hi = mm.get("quantities") or {}, mm.get("ci_low") or {}, mm.get("ci_high") or {}
    withheld = (mm.get("interval") or {}).get("withheld")
    d = mm.get("design")
    spec = ({"111": [("Within clusters", "within", "xw", "mw"), ("Between clusters", "between", "xb", "mb")],
             "211": [("Between clusters (X level 2)", "between", "x", "mb")],
             "221": [("Cluster level (X, M level 2)", "between", "x", "m")]}).get(d, [])
    stage = opts.get("stage", "none")
    tgt = (opts.get("target", "within") if d == "111" else "between") if stage != "none" else None
    out = []
    for title, lvl, a, b in spec:
        p = {"title": title, "x": names.get("predictor", "X"), "m": names.get("mediator", "M"),
             "y": names.get("outcome", "Y"), "a": coef.get(("M", a)), "b": coef.get(("Y", b)),
             "c": coef.get(("Y", a)), "ind": q.get(f"ind.{lvl}"),
             "lo": None if withheld else lo.get(f"ind.{lvl}"), "hi": None if withheld else hi.get(f"ind.{lvl}"),
             "sfx": {"111": "_w" if lvl == "within" else "_b"}.get(d, "")}
        if lvl == tgt:
            p["w"], p["w_on"] = names.get("moderator", "W"), "a" if stage == "first" else "b"
        out.append(p)
    return out


class MlmedPage(QWidget):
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
        self.route.setAccessibleName("Multilevel mediation or moderation analysis")
        for spec in MED.SPECS:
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
        self.refusal = QLabel("")
        self.refusal.setObjectName("hint")
        self.refusal.setWordWrap(True)
        self.refusal.setTextInteractionFlags(Qt.TextSelectableByMouse | Qt.TextSelectableByKeyboard)
        self.refusal.setFocusPolicy(Qt.StrongFocus)
        self.refusal.setAccessibleName("Refusal reason")
        self.refusal.setVisible(False)
        ll.addWidget(self.refusal)
        ll.addStretch()
        self.output = QTextBrowser()
        self.diagram = PathDiagram()
        self.estimands = QTextBrowser()
        self.tabs = QTabWidget()
        self.tabs.addTab(self.output, "Result")
        self.tabs.addTab(self.diagram, "Path diagram")
        self.tabs.addTab(self.estimands, "Estimands")
        split = QSplitter()
        split.addWidget(section_scroll(left, 420))
        split.addWidget(self.tabs)
        split.setSizes([440, 900])
        lay = QVBoxLayout(self)
        t = QLabel("Multilevel Mediation & Moderation")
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
        self.estimands.clear()
        self.diagram.set_result(None)
        self._show_refusal(None)

    def spec(self):
        return MED.BY_KEY[self.route.currentData()]

    def _rebuild(self) -> None:
        for form in (self.sform, self.oform):
            while form.rowCount():
                form.removeRow(0)
        self.option_widgets, self.slot_widgets = {}, {}
        spec = self.spec()
        for s in spec.slots:
            w = QComboBox()
            w.setAccessibleName(s.label)
            self.slot_widgets[s.key] = w
            self.sform.addRow(s.label, w)
        for o in spec.options:
            w = option_widget(o)
            w.setAccessibleName(o.label)
            self.option_widgets[o.key] = w
            self.oform.addRow(o.label, w)
        self._show_refusal(None)
        self._reload()

    def _reload(self) -> None:
        ds = self.state.dataset
        names = list(ds.variables) if ds is not None else []
        for s in self.spec().slots:
            w = self.slot_widgets[s.key]
            keep = w.currentData()
            w.clear()
            if s.min == 0:
                w.addItem("(none)", None)
            for n in names:
                w.addItem(ds.var(n).display_name, n)
            w.setCurrentIndex(max(0, w.findData(keep)))

    def set_request(self, vars_: dict[str, list[str]], opts: dict[str, Any]) -> None:
        """Fill the form (tests, transferred requests): slots by variable name, options by key."""
        for k, v in vars_.items():
            w = self.slot_widgets[k]
            w.setCurrentIndex(max(0, w.findData(v[0] if v else None)))
        for k, v in opts.items():
            w = self.option_widgets[k]
            if isinstance(w, QComboBox):
                w.setCurrentIndex(max(0, w.findData(v)))
            elif isinstance(w, QCheckBox):
                w.setChecked(bool(v))
            elif isinstance(w, QLineEdit):
                w.setText(str(v))
            else:
                w.setValue(v)

    def request(self) -> tuple[dict[str, list[str]], dict[str, Any]]:
        vars_: dict[str, list[str]] = {}
        for k, w in self.slot_widgets.items():
            if w.currentData():
                vars_[k] = [w.currentData()]
        return vars_, {k: widget_value(w) for k, w in self.option_widgets.items()}

    def _show_refusal(self, rec: dict[str, Any] | None) -> None:
        if not rec:
            self.refusal.setVisible(False)
            self.refusal.setText("")
            return
        self.refusal.setText(f"Refused: {rec['reason']}" + (f": {rec['detail']}" if rec.get("detail") else "")
                             + f" [{rec['id']}]. Supported alternative: {rec['alternative']}")
        self.refusal.setVisible(True)

    # ---- run -----------------------------------------------------------------------------------------------------
    def _run(self) -> None:
        ds = self.state.dataset
        if ds is None:
            return
        spec = self.spec()
        vars_, opts = self.request()
        self._show_refusal(None)
        try:
            clean = validate(spec, ds, vars_, opts)
            (MED.plan if spec.key == MED.KIND_MED else MED.mod_plan)(ds, vars_, clean)
        except Refused as e:
            rec = e.as_dict()
            self.output.setHtml(refusal_html(rec))
            self._show_refusal(rec)
            return
        except AnalysisInputError as e:
            self.output.setHtml(f"<p>{html.escape(str(e))}</p>")
            return
        self.output.setHtml("<p>Running in R…</p>")
        ctx = capture(self.state)
        stale = lambda: self.output.setHtml(f"<p>{STALE_NOTE}</p>")  # noqa: E731
        key = spec.key
        self.state.run_r(lambda s: MED.run(s, ds, key, vars_, opts),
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
            self._show_refusal(rec)
            self.output.setHtml(refusal_html(rec) + self.output.toHtml())
        self.diagram.set_result(result)
        self.estimands.setHtml(estimand_html(result))

    def shown(self) -> bool:
        return self.current is not None and live(self.state, self._ctx)
