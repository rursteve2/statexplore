"""v1.6.0 L01: Structured Mixed Models workspace (workstream E) - guided builder + tokenized formula editor, syntax and
design-matrix preview with rank check, model equation, explicit ML/REML / approximation / inference, and the fit route
(analysis.mixed_struct). Refused configurations show their stable id, reason and supported alternative; nothing is
evaluated as R code. Results are ordinary AnalysisResults (recorded script, exact numbers); stale completions are
dropped (isolation.bound)."""
from __future__ import annotations

import html
from typing import Any

from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QFormLayout, QGroupBox, QHBoxLayout, QLabel, QLineEdit, QPlainTextEdit, QPushButton,
    QSpinBox, QSplitter, QTextBrowser, QVBoxLayout, QWidget,
)

from ...analysis import mixed as MX
from ...analysis import mixed_struct as MS
from ...analysis import model_builder as MB
from ...core.refusals import Refused
from ..isolation import STALE_NOTE, bound, capture, live
from ..result_view import render
from ..state import AppState
from ..widgets.layout import section_scroll
from ..widgets.refusal_note import RefusalNote
from ..widgets.variable_selector import VariableSelector

INTRO = ("Build a mixed model from your variables: choose terms and random-effect blocks in the guided builder or "
         "write them in the structured editor (only variable names and the listed operators; nothing is run as code). "
         "Nesting is explicit: (1 | site/person) means person IDs numbered within site; separate blocks over shared "
         "IDs must be declared crossed. Estimation, approximation and inference are always stated.")
APPROX = [("laplace", "Laplace approximation"), ("aghq", "Adaptive Gauss-Hermite quadrature (integrated ML)")]


def refusal_html(rec: dict[str, Any]) -> str:
    return (f"<h3>Refused [{html.escape(rec['id'])}]</h3><p>{html.escape(rec['reason'])}"
            + (f": {html.escape(rec['detail'])}" if rec.get("detail") else "")
            + f"</p><p><b>Supported alternative:</b> {html.escape(rec['alternative'])}</p><p>Nothing was computed.</p>")


class MixedBuilderPage(QWidget):
    def __init__(self, state: AppState):
        super().__init__()
        self.state = state
        self.current = None
        self._ctx = None
        left = QWidget()
        ll = QVBoxLayout(left)
        # ---- guided builder ----
        gbox = QGroupBox("Guided builder")
        gf = QFormLayout(gbox)
        self.outcome = QComboBox()
        self.outcome.setAccessibleName("Outcome")
        gf.addRow("Outcome", self.outcome)
        self.predictors = VariableSelector(max_height=140)
        gf.addRow("Fixed predictors", self.predictors)
        self.interact = QCheckBox("Include all two-way interactions of the predictors")
        gf.addRow(self.interact)
        self.group1, self.group2 = QComboBox(), QComboBox()
        self.group1.setAccessibleName("Grouping factor 1")
        self.group2.setAccessibleName("Grouping factor 2")
        gf.addRow("Grouping factor", self.group1)
        gf.addRow("Second grouping factor", self.group2)
        self.relation = QComboBox()
        self.relation.addItem("second nested in first (IDs numbered within the first)", "nested")
        self.relation.addItem("crossed (the same ID is the same unit everywhere)", "crossed")
        self.relation.setAccessibleName("Relation of the grouping factors")
        gf.addRow("Relation", self.relation)
        self.slopes = VariableSelector(max_height=100)
        gf.addRow("Random slopes (first factor)", self.slopes)
        self.correlated = QCheckBox("Correlated random intercept and slopes ( | ); unticked = independent ( || )")
        self.correlated.setChecked(True)
        gf.addRow(self.correlated)
        self.build_btn = QPushButton("Write the formula")
        self.build_btn.clicked.connect(self._guided)
        gf.addRow(self.build_btn)
        ll.addWidget(gbox)
        # ---- editor + estimation ----
        ebox = QGroupBox("Structured formula editor")
        ef = QFormLayout(ebox)
        self.formula = QPlainTextEdit()
        self.formula.setAccessibleName("Model formula")
        self.formula.setPlaceholderText("y ~ x * time + (1 + time | person)")
        self.formula.setMaximumHeight(80)
        ef.addRow(self.formula)
        self.crossed = QLineEdit()
        self.crossed.setAccessibleName("Declared crossings")
        self.crossed.setPlaceholderText("rater x item; ...")
        ef.addRow("Declared crossings", self.crossed)
        self.family = QComboBox()
        for k, v in MB.FAMILY_TEXT.items():
            self.family.addItem(v, k)
        self.family.currentIndexChanged.connect(self._family_changed)
        self.link = QComboBox()
        self.method = QComboBox()
        self.inference = QComboBox()
        self.approx = QComboBox()
        self.nagq = QSpinBox()
        self.nagq.setRange(5, 50)
        self.nagq.setValue(MB.DEFAULT_AGHQ)
        for w, n in ((self.family, "Family"), (self.link, "Link"), (self.method, "Estimation"),
                     (self.inference, "Inference"), (self.approx, "Likelihood approximation"),
                     (self.nagq, "Quadrature nodes per dimension")):
            w.setAccessibleName(n)
            ef.addRow(n, w)
        self.vpc = QCheckBox("Variance partition (VPC) - random intercepts only")
        self.influence = QCheckBox("Cluster-deletion influence (refits; slower)")
        self.diagnostics = QCheckBox("Residual diagnostics")
        self.diagnostics.setChecked(True)
        for w in (self.vpc, self.influence, self.diagnostics):
            ef.addRow(w)
        ll.addWidget(ebox)
        row = QHBoxLayout()
        self.preview_btn = QPushButton("Preview")
        self.preview_btn.clicked.connect(self._preview)
        self.run_btn = QPushButton("Fit")
        self.run_btn.clicked.connect(self._run)
        row.addWidget(self.preview_btn)
        row.addWidget(self.run_btn)
        ll.addLayout(row)
        self.note = RefusalNote("Fit")
        ll.addWidget(self.note)
        ll.addStretch()
        self.output = QTextBrowser()
        split = QSplitter()
        split.addWidget(section_scroll(left, 460))
        split.addWidget(self.output)
        split.setSizes([480, 900])
        lay = QVBoxLayout(self)
        t = QLabel("Structured Mixed Models")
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
        self._family_changed()
        self._reload()

    # ---- state ----------------------------------------------------------------------------------------------------
    def _clear(self) -> None:
        self.current, self._ctx = None, None
        self.output.clear()
        self.note.reset()

    def _reload(self) -> None:
        ds = self.state.dataset
        names = list(ds.variables) if ds is not None else []
        for combo, none in ((self.outcome, False), (self.group1, False), (self.group2, True)):
            keep = combo.currentData()
            combo.clear()
            if none:
                combo.addItem("(none)", None)
            for n in names:
                combo.addItem(ds.var(n).display_name, n)
            combo.setCurrentIndex(max(0, combo.findData(keep)))
        self.predictors.set_variables(ds, names)
        self.slopes.set_variables(ds, names)

    def _family_changed(self) -> None:
        fam = self.family.currentData()
        self.link.clear()
        for k in MB.FAMILY_LINKS[fam]:
            self.link.addItem(k, k)
        glmm = fam != "gaussian"
        self.method.clear()
        for m in (["ML"] if glmm else ["REML", "ML"]):          # pre-filled defaults, always visible
            self.method.addItem(m, m)
        self.inference.clear()
        for k in (["z"] if glmm else ["satterthwaite", "kenward_roger", "z"]):
            self.inference.addItem(MB.INFERENCE[k], k)
        self.approx.clear()
        if glmm:
            for k, v in APPROX:
                self.approx.addItem(v, k)
        else:
            self.approx.addItem("exact likelihood (none needed)", None)
        self.approx.setEnabled(glmm)
        self.nagq.setEnabled(glmm)

    # ---- model ----------------------------------------------------------------------------------------------------
    def _guided(self) -> None:
        y = self.outcome.currentData()
        if not y:
            return
        preds = [p for p in self.predictors.selected() if p != y]
        g1, g2 = self.group1.currentData(), self.group2.currentData()
        groups = []
        if g1:
            slopes = [s for s in self.slopes.selected() if s in preds]
            if g2 and self.relation.currentData() == "nested":
                groups.append({"group": [g1, g2], "nested": True, "slopes": slopes,
                               "correlated": self.correlated.isChecked()})
            else:
                groups.append({"group": [g1], "slopes": slopes, "correlated": self.correlated.isChecked()})
                if g2:
                    groups.append({"group": [g2]})
                    self.crossed.setText(f"{g1} x {g2}")
        inter = [(a, b) for i, a in enumerate(preds) for b in preds[i + 1:]] if self.interact.isChecked() else []
        m = MB.guided(y, predictors=preds, interactions=inter, groups=groups)
        self.formula.setPlainText(MB.formula_text(m))

    def model(self) -> MB.StructuredModel:
        ds = self.state.dataset
        crossed = []
        for part in self.crossed.text().split(";"):
            bits = [b.strip() for b in part.replace("×", "x").split(" x ") if b.strip()]
            if len(bits) == 2:
                crossed.append(tuple(bits))
        fam = self.family.currentData()
        return MB.parse_formula(self.formula.toPlainText().strip(), set(ds.variables), family=fam,
                                link=self.link.currentData(), method=self.method.currentData(),
                                inference=self.inference.currentData(),
                                approximation=self.approx.currentData() if fam != "gaussian" else None,
                                nagq=self.nagq.value(), crossed=crossed)

    def options(self) -> MS.StructOptions:
        return MS.StructOptions(diagnostics=self.diagnostics.isChecked(), influence=self.influence.isChecked(),
                                vpc=self.vpc.isChecked())

    def _refused(self, e: Refused) -> None:
        self.output.setHtml(refusal_html(e.as_dict()))
        self.note.refuse(e.rid, e.reason + (f": {e.detail}" if e.detail else ""), self.run_btn, key="model")

    def _preview(self) -> None:
        ds = self.state.dataset
        if ds is None:
            return
        self.note.reset()
        try:
            m = self.model()
            flags = MB.check(ds, m)
            des = MB.design_matrix(ds, m)
        except Refused as e:
            self._refused(e)
            return
        except Exception as e:  # noqa: BLE001 - shown, never swallowed
            self.output.setHtml(f"<p>{html.escape(str(e))}</p>")
            return
        name = lambda v: ds.var(v).display_name  # noqa: E731
        head = "".join(f"<th>{html.escape(c)}</th>" for c in des.labels)
        body = "".join("<tr>" + "".join(f"<td>{v:.6g}</td>" for v in row) + "</tr>" for row in des.X[:8])
        self.output.setHtml(
            "<h3>Model syntax (as fitted)</h3><pre>" + html.escape(MB.formula_text(m, name)) + "</pre>"
            "<h3>Model equation</h3><pre>" + html.escape(MB.equation(m, None, name)) + "</pre>"
            f"<p>Engine: {html.escape(m.selected_engine())}; {html.escape(m.approximation_label())}; inference: "
            f"{html.escape(MB.INFERENCE[m.inference])}.</p>"
            f"<h3>Design matrix (first rows of {len(des.row_index)})</h3><p>columns {len(des.columns)}, rank {des.rank}"
            + (f"; not estimable: {html.escape(', '.join(des.nonestimable))}" if des.nonestimable else "")
            + f"</p><table border='1' cellspacing='0'><tr>{head}</tr>{body}</table>"
            + "".join(f"<p><b>Check [{html.escape(f.rid)}]:</b> {html.escape(f.detail)}</p>" for f in flags))

    def _run(self) -> None:
        ds = self.state.dataset
        if ds is None:
            return
        self.note.reset()
        try:
            m = self.model()
            spec = MX.MixedSpec.from_model(m)
            opts = self.options()
            MS.validate(ds, spec, opts)
        except Refused as e:
            self._refused(e)
            return
        except Exception as e:  # noqa: BLE001
            self.output.setHtml(f"<p>{html.escape(str(e))}</p>")
            return
        self.output.setHtml("<p>Running in R…</p>")
        ctx = capture(self.state)
        stale = lambda: self.output.setHtml(f"<p>{STALE_NOTE}</p>")  # noqa: E731
        self.state.run_r(lambda s: MS.run(s, ds, spec, opts),
                         bound(self.state, ctx, lambda o: self._done(o, ctx), stale),
                         bound(self.state, ctx, lambda msg: self.output.setHtml(
                             f"<p style='color:#c62828'>{html.escape(msg)}</p>"), stale))

    def _done(self, out, ctx=None) -> None:
        result, artifacts = out
        self.state.add_result(result, artifacts)
        self.current, self._ctx = result, ctx if ctx is not None else capture(self.state)
        rec = result.values.get("refusal")
        if rec:
            self.output.setHtml(refusal_html(rec))
            return
        render(self.output, result, artifacts)
        eq = result.values.get("equation")
        if eq:
            self.output.append("<h3>Fitted model equation</h3><pre>" + html.escape(eq) + "</pre>")

    def shown(self) -> bool:
        return self.current is not None and live(self.state, self._ctx)
