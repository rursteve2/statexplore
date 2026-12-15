"""v1.6.0 L06-L08 (workstream F): Longitudinal Growth & Covariance workspace - growth builder (explicit time, units,
origin, knots; linear / centred quadratic / continuous piecewise / natural or B-spline), random subject effects and
Gaussian residual covariance structures, the within-between (contextual effect) builder on D04 derived variables, and
the verified nonlinear growth curves (SSasymp / SSlogis). Results are ordinary AnalysisResults of kind
"mixed_longitudinal" (analysis.long_struct on top of the structured mixed-model route); plots are drawn from the stored
values only (viz.long_viz). Refused configurations show their stable id, reason and supported alternative. Stale
completions are dropped (isolation.bound)."""
from __future__ import annotations

import html
from typing import Any

from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QFormLayout, QGroupBox, QHBoxLayout, QLabel, QLineEdit, QMessageBox, QPushButton,
    QSplitter, QTabWidget, QTextBrowser, QVBoxLayout, QWidget,
)

from ...analysis import long_struct as LS
from ...analysis import mixed_struct as MS
from ...analysis import model_builder as MB
from ...core.refusals import Refused
from ..isolation import STALE_NOTE, bound, capture, live
from ..result_view import render
from ..state import AppState
from ..widgets.layout import section_scroll
from ..widgets.payload_canvas import PayloadCanvas
from ..widgets.refusal_note import RefusalNote
from ..widgets.variable_selector import VariableSelector
from .mixed_builder import refusal_html

INTRO = ("Longitudinal models with an explicit time coding: declare the numeric time variable, its units and origin "
         "(the schedule is never taken from row order), the growth form and knots, the random part on the subject and "
         "an optional residual covariance structure. Within-between models decompose a predictor into the deviation "
         "from the subject's own mean and the subject mean (derived variables with recorded eligible rows). Curve values "
         "and slopes are reported at the times you declare, inside the observed range.")
MODES = [("growth", "Growth curve (linear / quadratic / piecewise / spline)"),
         ("wb", "Within-between (contextual) effects"), ("nonlinear", "Nonlinear growth (asymptotic / logistic)")]


def _nums(text: str) -> list[float]:
    return LS._nums_text(text)


class LongBuilderPage(QWidget):
    def __init__(self, state: AppState):
        super().__init__()
        self.state = state
        self.current = None
        self._ctx = None
        self.wb_decl: dict[str, Any] | None = None
        left = QWidget()
        ll = QVBoxLayout(left)
        box = QGroupBox("Data, subject and time")
        f = QFormLayout(box)
        self.mode = QComboBox()
        for k, v in MODES:
            self.mode.addItem(v, k)
        self.mode.currentIndexChanged.connect(self._mode_changed)
        self.outcome, self.subject, self.time = QComboBox(), QComboBox(), QComboBox()
        self.units, self.origin = QLineEdit(), QLineEdit()
        self.units.setPlaceholderText("e.g. weeks (required)")
        self.origin.setPlaceholderText("blank: 0 (quadratic: mean analysed time, 6 digits)")
        for w, n in ((self.mode, "Model"), (self.outcome, "Outcome"), (self.subject, "Subject"), (self.time, "Time"),
                     (self.units, "Time units"), (self.origin, "Time origin")):
            w.setAccessibleName(n)
            f.addRow(n, w)
        ll.addWidget(box)
        # ---- growth ----
        self.gbox = QGroupBox("Growth and covariance")
        g = QFormLayout(self.gbox)
        self.form = QComboBox()
        for k, v in LS.FORMS.items():
            self.form.addItem(v, k)
        self.knots = QLineEdit()
        self.knots.setPlaceholderText("piecewise / spline knots, e.g. 3; 6.5")
        self.covariates = VariableSelector(max_height=90)
        self.by = VariableSelector(max_height=90)
        self.random = QComboBox()
        for k, v in (("intercept", "random intercept"), ("linear", "random intercept + linear time slope"),
                     ("all", "random intercept + every time column"), ("none", "none (residual structure only)")):
            self.random.addItem(v, k)
        self.residual = QComboBox()
        self.residual.addItem("independent", None)
        for k, v in LS.STRUCTURES.items():
            self.residual.addItem(v, k)
        self.residual.currentIndexChanged.connect(self._inference_choices)
        self.random.currentIndexChanged.connect(self._inference_choices)
        for w, n in ((self.form, "Growth form"), (self.knots, "Knots"), (self.covariates, "Covariates"),
                     (self.by, "Time-varying effect of"), (self.random, "Random part"),
                     (self.residual, "Residual covariance")):
            w.setAccessibleName(n)
            g.addRow(n, w)
        ll.addWidget(self.gbox)
        # ---- within-between ----
        self.wbox = QGroupBox("Within-between decomposition")
        w = QFormLayout(self.wbox)
        self.wb_x = QComboBox()
        self.wb_x.setAccessibleName("Predictor to decompose")
        self.wb_param = QComboBox()
        self.wb_param.addItem("within + between (contextual = between - within)", "wb")
        self.wb_param.addItem("Mundlak: x + subject mean (coefficient of the mean = contextual)", "mundlak")
        self.wb_center = QCheckBox("Centre the subject mean on the grand mean")
        self.wb_weight = QComboBox()
        self.wb_weight.addItem("grand mean person-weighted (each subject 1)", "person")
        self.wb_weight.addItem("grand mean observation-weighted", "observation")
        self.wb_btn = QPushButton("Create within / between variables…")
        self.wb_btn.clicked.connect(self._make_wb)
        self.wb_info = QLabel("No decomposition yet.")
        self.wb_info.setWordWrap(True)
        self.wb_slope = QCheckBox("Random slope of the within component")
        for wd, n in ((self.wb_x, "Predictor"), (self.wb_param, "Parameterization"), (self.wb_weight, "Weighting")):
            wd.setAccessibleName(n)
            w.addRow(n, wd)
        for wd in (self.wb_center, self.wb_btn, self.wb_info, self.wb_slope):
            w.addRow(wd)
        ll.addWidget(self.wbox)
        # ---- nonlinear ----
        self.nbox = QGroupBox("Nonlinear growth")
        nf = QFormLayout(self.nbox)
        self.nl_model = QComboBox()
        self.nl_model.addItem("asymptotic regression SSasymp (Asym, R0, lrc)", "SSasymp")
        self.nl_model.addItem("three-parameter logistic SSlogis (Asym, xmid, scal)", "SSlogis")
        self.nl_model.setAccessibleName("Nonlinear model")
        nf.addRow("Curve", self.nl_model)
        nf.addRow(QLabel("Random effect on the asymptote only; ML (Lindstrom-Bates); Wald z inference."))
        ll.addWidget(self.nbox)
        # ---- estimation and output ----
        ebox = QGroupBox("Estimation and output")
        e = QFormLayout(ebox)
        self.method, self.inference = QComboBox(), QComboBox()
        self.times = QLineEdit()
        self.times.setPlaceholderText("curve values / slopes at times, e.g. 0; 4; 8")
        for wd, n in ((self.method, "Estimation"), (self.inference, "Inference"), (self.times, "Declared times")):
            wd.setAccessibleName(n)
            e.addRow(n, wd)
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
        self.tabs = QTabWidget()
        self.tabs.addTab(self.output, "Results")
        self.canvases: list[PayloadCanvas] = []
        split = QSplitter()
        split.addWidget(section_scroll(left, 460))
        split.addWidget(self.tabs)
        split.setSizes([480, 900])
        lay = QVBoxLayout(self)
        t = QLabel("Longitudinal Growth & Covariance")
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
        self._mode_changed()
        self._reload()

    # ---- state ----------------------------------------------------------------------------------------------------
    def _clear(self) -> None:
        self.current, self._ctx, self.wb_decl = None, None, None
        self.output.clear()
        self.note.reset()
        self.wb_info.setText("No decomposition yet.")
        self._set_plots([])

    def _reload(self) -> None:
        ds = self.state.dataset
        names = list(ds.variables) if ds is not None else []
        for combo in (self.outcome, self.subject, self.time, self.wb_x):
            keep = combo.currentData()
            combo.clear()
            for n in names:
                combo.addItem(ds.var(n).display_name, n)
            combo.setCurrentIndex(max(0, combo.findData(keep)))
        self.covariates.set_variables(ds, names)
        self.by.set_variables(ds, names)

    def _mode_changed(self) -> None:
        mode = self.mode.currentData()
        self.gbox.setVisible(mode == "growth")
        self.wbox.setVisible(mode == "wb")
        self.nbox.setVisible(mode == "nonlinear")
        self.method.clear()
        for k in (["ML"] if mode == "nonlinear" else ["REML", "ML"]):     # pre-filled defaults, always visible
            self.method.addItem(k, k)
        self._inference_choices()

    def _engine(self) -> str:
        if self.mode.currentData() == "nonlinear":
            return "nlme"
        if self.mode.currentData() == "growth" and self.residual.currentData():
            if self.random.currentData() != "none":
                return "lme"
            return "gls" if self.residual.currentData() == "hetero" else "mmrm"
        return "lmer"

    def _inference_choices(self) -> None:
        self.inference.clear()
        ks = ["z"] if self._engine() in ("gls", "lme", "nlme") else ["satterthwaite", "kenward_roger", "z"]
        for k in ks:
            self.inference.addItem(MB.INFERENCE[k], k)

    # ---- model ----------------------------------------------------------------------------------------------------
    def _make_wb(self) -> None:
        ds = self.state.dataset
        x, g = self.wb_x.currentData(), self.subject.currentData()
        if ds is None or not x or not g:
            return
        centred = self.wb_center.isChecked()
        msg = (f"Create two derived variables from {ds.var(x).display_name} by {ds.var(g).display_name}: the "
               f"within-subject deviation (x - subject mean) and the subject mean"
               f"{' centred on the ' + self.wb_weight.currentText() if centred else ''}. Eligible rows: every row "
               "with a value (recorded in the lineage). Continue?")
        if QMessageBox.question(self, "Within-between variables", msg) != QMessageBox.Yes:
            return
        try:
            self.wb_decl = LS.make_wb_variables(ds, x, g, weight=self.wb_weight.currentData(),
                                                centred_between=centred, confirmed=True)
        except Refused as e:
            self._refused(e)
            return
        except Exception as e:  # noqa: BLE001 - shown, never swallowed
            self.wb_info.setText(html.escape(str(e)))
            return
        self.state.metadata_changed.emit()
        self.wb_info.setText(f"Within: {self.wb_decl['within']}; between: {self.wb_decl['between']} (D04, lineage "
                             "recorded).")

    def model(self) -> tuple[MB.StructuredModel, dict[str, Any]]:
        ds = self.state.dataset
        mode = self.mode.currentData()
        y, s, t = self.outcome.currentData(), self.subject.currentData(), self.time.currentData()
        lo: dict[str, Any] = {"times": _nums(self.times.text())}
        if mode == "nonlinear":
            m = LS.nonlinear_model(y, time=t, units=self.units.text(), subject=s, model=self.nl_model.currentData(),
                                   method=self.method.currentData())
            return m, lo
        if mode == "wb":
            if not self.wb_decl:
                raise LS.LongInputError("Create the within / between variables first.")
            d = dict(self.wb_decl, param=self.wb_param.currentData())
            covs = [c for c in self.covariates.selected() if c not in (y, s)]
            m = LS.wb_model(y, [d], covariates=covs, subject=s, method=self.method.currentData(),
                            inference=self.inference.currentData(),
                            random_slopes=[d["within"]] if self.wb_slope.isChecked() and d["param"] == "wb" else ())
            return m, {"traces": 0}
        origin = _nums(self.origin.text())
        covs = [c for c in self.covariates.selected() if c not in (y, s, t)]
        by = [c for c in self.by.selected() if c not in (y, s, t)]
        m = LS.build(ds, y, time=t, units=self.units.text(), subject=s, form=self.form.currentData(),
                     origin=origin[0] if origin else None, knots=_nums(self.knots.text()), covariates=covs, by=by,
                     random=self.random.currentData(), residual=self.residual.currentData(),
                     method=self.method.currentData(), inference=self.inference.currentData())
        if by:
            f = MB._frame(ds, m)
            base = LS.default_profile(ds, m)
            cat = [b for b in by if ds.var(b).is_categorical]
            if cat:   # one profile per observed level of the first categorical time-varying predictor (visible)
                lo["profiles"] = [{**base, cat[0]: lev} for lev in MB._levels_present(ds, cat[0], f[cat[0]])]
        return m, lo

    def _refused(self, e: Refused) -> None:
        self.output.setHtml(refusal_html(e.as_dict()))
        self.note.refuse(e.rid, e.reason + (f": {e.detail}" if e.detail else ""), self.run_btn, key="model")

    def _preview(self) -> None:
        ds = self.state.dataset
        if ds is None:
            return
        self.note.reset()
        try:
            m, lo = self.model()
            mm, des, flags = MS.validate(ds, m, MS.StructOptions(long=lo))
            sets = LS.contrast_sets(ds, mm, des, lo) if not m.nonlinear else {}
        except Refused as e:
            self._refused(e)
            return
        except Exception as e:  # noqa: BLE001
            self.output.setHtml(f"<p>{html.escape(str(e))}</p>")
            return
        name = lambda v: ds.var(v).display_name  # noqa: E731
        req = "".join(f"<li>{html.escape(r['label'])}</li>" for rows in sets.values() for r in rows)
        eq = LS.equation(m, type("R", (), {"values": {}})(), ds) or MB.equation(m, None, name)
        self.output.setHtml(
            ("<h3>Model syntax (as fitted)</h3><pre>" + html.escape(MB.formula_text(m, name)) + "</pre>"
             if not m.nonlinear else "")
            + "<h3>Model equation</h3><pre>" + html.escape(eq) + "</pre>"
            + f"<p>Engine: {html.escape(m.selected_engine())}; estimation {html.escape(m.method or '')}; inference: "
              f"{html.escape(MB.INFERENCE.get(m.inference or '', ''))}.</p>"
            + (f"<h3>Requested contrasts</h3><ul>{req}</ul>" if req else "")
            + "".join(f"<p><b>Check [{html.escape(f.rid)}]:</b> {html.escape(f.detail)}</p>" for f in flags))

    def _run(self) -> None:
        ds = self.state.dataset
        if ds is None:
            return
        self.note.reset()
        try:
            m, lo = self.model()
            opts = MS.StructOptions(long=lo, diagnostics=m.selected_engine() == "lmer")
            MS.validate(ds, m, opts)
        except Refused as e:
            self._refused(e)
            return
        except Exception as e:  # noqa: BLE001
            self.output.setHtml(f"<p>{html.escape(str(e))}</p>")
            return
        self.output.setHtml("<p>Running in R…</p>")
        ctx = capture(self.state)
        stale = lambda: self.output.setHtml(f"<p>{STALE_NOTE}</p>")  # noqa: E731
        self.state.run_r(lambda s: MS.run(s, ds, m, opts),
                         bound(self.state, ctx, lambda o: self._done(o, ctx), stale),
                         bound(self.state, ctx, lambda msg: self.output.setHtml(
                             f"<p style='color:#c62828'>{html.escape(msg)}</p>"), stale))

    def _done(self, out, ctx=None) -> None:
        result, artifacts = out
        self.state.add_result(result, artifacts)
        self.show_result(result, artifacts, ctx)

    def show_result(self, result, artifacts=None, ctx=None) -> None:
        self.current, self._ctx = result, ctx if ctx is not None else capture(self.state)
        rec = result.values.get("refusal")
        if rec:
            self.output.setHtml(refusal_html(rec))
            self._set_plots([])
            return
        render(self.output, result, artifacts or {})
        eq = result.values.get("equation")
        if eq:
            self.output.append("<h3>Fitted model equation</h3><pre>" + html.escape(eq) + "</pre>")
        from ...viz.long_viz import payloads

        self._set_plots(payloads(result))

    def _set_plots(self, payloads) -> None:
        while self.tabs.count() > 1:
            self.tabs.removeTab(1)
        self.canvases = []
        for p in payloads:
            c = PayloadCanvas(p.title)
            c.set_payload(p)
            self.canvases.append(c)
            self.tabs.addTab(c, p.title)

    def shown(self) -> bool:
        return self.current is not None and live(self.state, self._ctx)
