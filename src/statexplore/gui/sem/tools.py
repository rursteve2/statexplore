"""v1.7.0 integration: GUI surfaces of the group B / C / D analyses on the CFA / SEM page.

* ModificationBox (B): the modification-index rows of the shown CURRENT fit; a row is added only after the explicit
  confirmation (checkbox: data-driven, exploratory) and becomes a NEW model version (the fitted one is kept).
* NestedBox (B07): likelihood-ratio / scaled difference test of two model versions' current fits (first = restricted).
* MediationBox (C): X, mediators (in order), Y, serial / parallel, covariates, mediator residual covariances ->
  mediation.build -> controller.apply (named indirect / direct / total effects).
* BootstrapBox (C): resamples + seed (both required, nothing defaulted silently); offered only for the validated route
  (ML, listwise, one group, no ordered indicators) - otherwise disabled with the reason.
* InvariancePanel (D): continuous / ordered measurement invariance or structural equality of the selected version,
  explicit steps, partial releases chosen from the model's parameters, the latent-means gate result; results as
  group D's tables. A plain multigroup fit's latent-mean listing is never presented as a comparison.
"""
from __future__ import annotations

import html
from typing import Any

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView, QCheckBox, QComboBox, QFormLayout, QGroupBox, QHBoxLayout, QLabel, QLineEdit, QListWidget,
    QListWidgetItem, QPushButton, QSpinBox, QVBoxLayout, QWidget,
)

from ...analysis.sem.refusals import SemRefused


def _note(text: str = "") -> QLabel:
    lab = QLabel(text)
    lab.setWordWrap(True)
    lab.setTextFormat(Qt.RichText)
    lab.setTextInteractionFlags(Qt.TextSelectableByMouse)
    return lab


def stale_banner(ctl: Any, result: Any, what: str) -> str:
    """v170/fix2 (review F-9): a PREVIOUS-result banner for an invariance / nested result whose model or data changed
    ('' while it is current). Spec A: any model or data change invalidates active results until they are rerun."""
    from ...analysis.sem.state import derived_stale_reasons

    if result is None or ctl.project is None:
        return ""
    why = derived_stale_reasons(result, ctl.store, ctl.dataset)
    if not why:
        return ""
    return (f"<p><b>PREVIOUS RESULT</b> — the model or the data changed after this {html.escape(what)}: "
            + html.escape("; ".join(why)) + ". It is not current, is not exported as current, and must be run again "
            "before it is used.</p>")


# ---- B: modification indices --------------------------------------------------------------------------------------

class ModificationBox(QGroupBox):
    def __init__(self, controller: Any, result: Any, current: bool):
        super().__init__("Apply a modification (exploratory)")
        self.ctl, self.result = controller, result
        lay = QVBoxLayout(self)
        rows = (((result.values.get("sem") or {}).get("blocks") or {}).get("modindices") or {}).get("rows") or []
        self.rows = [r for r in rows if r.get("op") in ("=~", "~~", "~")]
        self.combo = QComboBox()
        self.combo.setAccessibleName("Modification to apply")
        for r in self.rows:
            g = f" [{r.get('group_label')}]" if r.get("group_label") else ""
            self.combo.addItem(f"{r['lhs']} {r['op']} {r['rhs']}{g}  MI {r.get('mi', 0):.2f}  EPC "
                               f"{(r.get('epc') or 0):.3f}", self.combo.count())
        self.confirm = QCheckBox("I confirm this data-driven change: it is exploratory and the modified model must be "
                                 "confirmed on new data")
        self.apply_btn = QPushButton("Add as a new model version")
        self.apply_btn.clicked.connect(lambda: self.apply_selected())
        from ...analysis.sem.modindex import not_usable

        self.not_usable = not_usable(result)      # v170/fix2 (review F-8): never from an unusable fit
        self.note = _note(("<b>Not offered:</b> " + html.escape(self.not_usable) + ". Modification indices of such a "
                           "fit are not valid prompts." if self.not_usable else
                           "Modification indices are prompts, never applied automatically. The current version and "
                           "its fit are kept; the new version is unfitted until you fit it.") if current else
                          "Only the CURRENT fit of the selected version can be modified: refit first.")
        for w in (self.combo, self.confirm, self.apply_btn, self.note):
            lay.addWidget(w)
        ok = bool(self.rows) and current and not self.not_usable
        for w in (self.combo, self.confirm, self.apply_btn):
            w.setEnabled(ok)

    def apply_selected(self) -> Any:
        if not self.rows:
            return None
        row = self.rows[self.combo.currentIndex()]
        slot = self.ctl.apply_modification(self.result, row, confirmed=self.confirm.isChecked())
        if slot is None and self.ctl.last_refusal is not None:
            self.note.setText(html.escape(self.ctl.last_refusal.text()))
        return slot


# ---- B07: nested comparison ---------------------------------------------------------------------------------------

class NestedBox(QGroupBox):
    def __init__(self, controller: Any, pick: Any):
        super().__init__("Nested model test (two versions)")
        self.ctl, self.pick = controller, pick          # pick() -> (first slot, second slot)
        lay = QVBoxLayout(self)
        lay.addWidget(_note("The first model is the RESTRICTED one (nested in the second). Both need a current fit on "
                            "the same data and rows; the method follows the estimator (ML: LR difference, MLR: "
                            "Satorra-Bentler 2001 scaled difference, WLSMV: DIFFTEST-type). Robust chi-squares are "
                            "never subtracted. Incompatible or non-nested models are refused with the reason."))
        self.run_btn = QPushButton("Test first (restricted) vs second")
        self.run_btn.clicked.connect(self.run)
        lay.addWidget(self.run_btn, 0, Qt.AlignLeft)
        self.out = _note("")
        lay.addWidget(self.out)
        controller.analysis_finished.connect(self._finished)
        controller.analysis_failed.connect(lambda k, m: k == "nested" and self.out.setText(html.escape(m)))
        self.result: Any = None
        self._html = ""

    def refresh_status(self) -> None:
        """Label the shown comparison PREVIOUS once a compared model or the data changed (review F-9)."""
        if self.result is not None and self._html:
            self.out.setText(stale_banner(self.ctl, self.result, "comparison") + self._html)

    def run(self) -> bool:
        a, b = self.pick()
        if a is None or b is None or a is b:
            self.out.setText("Choose two different model versions above.")
            return False
        self.out.setText("Testing in R…")
        ok = self.ctl.run_nested(a, b)
        if not ok and self.ctl.last_refusal is not None:
            self.out.setText(html.escape(self.ctl.last_refusal.text()))
        return ok

    def _finished(self, kind: str, res: Any) -> None:
        if kind != "nested":
            return
        self.result = res
        self._html = ""
        rec = res.values.get("refusal")
        if rec:
            self.out.setText(f"<b>Refused [{html.escape(rec.get('id', ''))}]</b> {html.escape(rec.get('reason', ''))}"
                             f": {html.escape(rec.get('detail', ''))}")
            return
        from .results import cell_text

        parts = []
        for t in res.tables:
            parts.append(f"<b>{html.escape(t.name)}</b><table border='1' cellspacing='0' cellpadding='3'><tr>"
                         + "".join(f"<th>{html.escape(c)}</th>" for c in t.columns) + "</tr>"
                         + "".join("<tr>" + "".join(f"<td>{html.escape(cell_text(v, c))}</td>"
                                                    for v, c in zip(r, t.columns)) + "</tr>" for r in t.rows)
                         + f"</table><i>{html.escape(t.notes or '')}</i>")
        self._html = "".join(parts) or "No test statistic."
        self.refresh_status()


# ---- C: mediation builder and bootstrap ---------------------------------------------------------------------------

class MediationBox(QGroupBox):
    def __init__(self, controller: Any):
        super().__init__("Mediation (indirect, direct and total effects)")
        self.ctl = controller
        f = QFormLayout(self)
        self.x, self.y = QComboBox(), QComboBox()
        self.x.setAccessibleName("Mediation predictor X")
        self.y.setAccessibleName("Mediation outcome Y")
        self.mediators = QListWidget()
        self.mediators.setAccessibleName("Mediators (in order)")
        self.mediators.setSelectionMode(QAbstractItemView.MultiSelection)
        self.mediators.setMaximumHeight(90)
        self.covariates = QListWidget()
        self.covariates.setAccessibleName("Covariates")
        self.covariates.setSelectionMode(QAbstractItemView.MultiSelection)
        self.covariates.setMaximumHeight(70)
        self.serial = QCheckBox("serial (a chain in the listed order)")
        self.medcov = QCheckBox("residual covariances among parallel mediators")
        self.build_btn = QPushButton("Build mediation model")
        self.build_btn.clicked.connect(self.build)
        self.note = _note("Variables or factors of the current model (factors keep their indicators). Indirect "
                          "effects are associations under the assumed model, not proof of causal mediation.")
        f.addRow("X", self.x)
        f.addRow("Mediators", self.mediators)
        f.addRow("Y", self.y)
        f.addRow("Covariates", self.covariates)
        f.addRow(self.serial)
        f.addRow(self.medcov)
        f.addRow(self.build_btn)
        f.addRow(self.note)
        self.reload()

    def names(self) -> list[str]:
        out: list[str] = []
        m = self.ctl.model
        if m is not None:
            out += list(m.latents())
        ds = self.ctl.dataset
        if ds is not None:
            from .builder import ineligible_reason

            out += [n for n in ds.variables if not ineligible_reason(ds, n) and n not in out]
        return out

    def reload(self) -> None:
        names = self.names()
        for c in (self.x, self.y):
            keep = c.currentData()
            c.clear()
            for n in names:
                c.addItem(n, n)
            c.setCurrentIndex(max(0, c.findData(keep)))
        for lw in (self.mediators, self.covariates):
            keep = {i.data(Qt.UserRole) for i in lw.selectedItems()}
            lw.clear()
            for n in names:
                it = QListWidgetItem(n)
                it.setData(Qt.UserRole, n)
                lw.addItem(it)
                it.setSelected(n in keep)

    def set_spec(self, x: str, mediators: list[str], y: str, covariates: list[str] = (), serial: bool = False,
                 mediator_covariances: bool = False) -> None:
        self.x.setCurrentIndex(self.x.findData(x))
        self.y.setCurrentIndex(self.y.findData(y))
        self._order = list(mediators)
        for lw, sel in ((self.mediators, mediators), (self.covariates, covariates)):
            for i in range(lw.count()):
                lw.item(i).setSelected(lw.item(i).data(Qt.UserRole) in sel)
        self.serial.setChecked(serial)
        self.medcov.setChecked(mediator_covariances)

    def spec(self) -> Any:
        from ...analysis.sem.mediation import MediationSpec

        sel = [i.data(Qt.UserRole) for i in self.mediators.selectedItems()]
        order = [n for n in getattr(self, "_order", []) if n in sel] + [n for n in sel if n not in
                                                                       getattr(self, "_order", [])]
        m = self.ctl.model
        meas = {}
        if m is not None:
            for f in m.latents():
                meas[f] = tuple(p.rhs for p in m.params if p.op == "=~" and p.lhs == f)
        roles = {self.x.currentData(), self.y.currentData(), *order,
                 *[i.data(Qt.UserRole) for i in self.covariates.selectedItems()]}
        return MediationSpec(self.x.currentData() or "", tuple(order), self.y.currentData() or "",
                             serial=self.serial.isChecked(),
                             covariates=tuple(i.data(Qt.UserRole) for i in self.covariates.selectedItems()),
                             mediator_covariances=self.medcov.isChecked(),
                             measurement={f: v for f, v in meas.items() if f in roles})

    def build(self) -> bool:
        from ...analysis.sem import mediation as MED

        try:
            base = self.ctl.model
            model = MED.build(self.spec(), base.options if base is not None else None)
        except SemRefused as e:
            self.ctl.report_refusal(e, "mediation")
            self.note.setText(html.escape(e.text()))
            return False
        ok = self.ctl.apply(model, "mediation")
        self.note.setText("Mediation model applied: fit it to see the defined effects." if ok else
                          html.escape(self.ctl.last_refusal.text() if self.ctl.last_refusal else "refused"))
        return ok


class BootstrapBox(QGroupBox):
    def __init__(self, controller: Any):
        super().__init__("Bootstrap intervals (percentile)")
        self.ctl = controller
        f = QFormLayout(self)
        self.B = QSpinBox()
        self.B.setRange(0, 20000)
        self.B.setSpecialValueText("off (delta method)")
        self.B.setAccessibleName("Bootstrap resamples")
        self.seed = QLineEdit()
        self.seed.setPlaceholderText("required, e.g. 20261224")
        self.seed.setAccessibleName("Bootstrap seed")
        self.apply_btn = QPushButton("Apply bootstrap settings")
        self.apply_btn.clicked.connect(self.apply)
        self.note = _note("")
        f.addRow("Resamples", self.B)
        f.addRow("Seed", self.seed)
        f.addRow(self.apply_btn)
        f.addRow(self.note)
        self.reload()

    def route_reason(self) -> str:
        m = self.ctl.model
        if m is None:
            return "build a model first"
        o = m.options
        bad = [w for w, c in (("estimator " + o.estimator, o.estimator != "ML"), ("missing " + o.missing,
                              o.missing != "listwise"), ("multigroup", bool(o.group)),
                              ("ordered indicators", bool(o.ordered))) if c]
        return ("not offered for " + ", ".join(bad) + " (validated only for ML, complete cases, one group, "
                "continuous indicators)") if bad else ""

    def reload(self) -> None:
        why = self.route_reason()
        m = self.ctl.model
        self.B.setValue(int(m.options.bootstrap) if m is not None else 0)
        self.seed.setText("" if m is None or m.options.seed is None else str(m.options.seed))
        for w in (self.B, self.seed, self.apply_btn):
            w.setEnabled(not why or (m is not None and m.options.bootstrap > 0))
        self.note.setText(html.escape(why) if why else "Every resample refits the model; failed resamples are "
                          "counted, never redrawn. The seed and all counts are recorded with the result.")

    def apply(self) -> bool:
        txt = self.seed.text().strip()
        try:
            seed = int(txt) if txt else None
        except ValueError:
            self.ctl.report_refusal(SemRefused("sem.options.unsupported", f"seed {txt!r} is not a whole number"),
                                    "bootstrap")
            return False
        ok = self.ctl.apply_options("bootstrap", bootstrap=int(self.B.value()), seed=seed)
        if not ok and self.ctl.last_refusal is not None:
            self.note.setText(html.escape(self.ctl.last_refusal.text()))
        return ok


# ---- D: invariance -------------------------------------------------------------------------------------------------

class InvariancePanel(QWidget):
    def __init__(self, controller: Any):
        super().__init__()
        self.ctl = controller
        self.result: Any = None
        self.tables: list[Any] = []
        lay = QVBoxLayout(self)
        lay.addWidget(_note("Measurement invariance (or equality of structural paths) across the groups of the "
                            "selected model version: each step is its own fitted model; comparisons use the method of "
                            "the estimator and are withheld when not nested. Latent means are compared only after the "
                            "gate (equal intercepts / thresholds, two anchor items per factor) - the app never "
                            "declares that invariance holds."))
        f = QFormLayout()
        self.family = QComboBox()
        self.family.addItem("measurement invariance", "measurement")
        self.family.addItem("structural paths equal across groups", "structural")
        self.family.setAccessibleName("Invariance family")
        self.family.currentIndexChanged.connect(lambda _i: self.reload())
        self.param = QComboBox()
        self.param.addItem("delta (default)", "delta")
        self.param.addItem("theta (needed for residual equality)", "theta")
        self.param.setAccessibleName("Ordinal parameterization")
        f.addRow("Family", self.family)
        f.addRow("Ordinal parameterization", self.param)
        lay.addLayout(f)
        self.steps_box = QWidget()
        self.steps_lay = QHBoxLayout(self.steps_box)
        self.steps_lay.setContentsMargins(0, 0, 0, 0)
        self.steps: dict[str, QCheckBox] = {}
        lay.addWidget(self.steps_box)
        lay.addWidget(QLabel("Partial invariance: release these parameters (select):"))
        self.releases = QListWidget()
        self.releases.setSelectionMode(QAbstractItemView.MultiSelection)
        self.releases.setAccessibleName("Partial releases")
        self.releases.setMaximumHeight(110)
        lay.addWidget(self.releases)
        self.run_btn = QPushButton("Run invariance sequence")
        self.run_btn.clicked.connect(self.run)
        lay.addWidget(self.run_btn, 0, Qt.AlignLeft)
        self.out = _note("")
        lay.addWidget(self.out)
        lay.addStretch()
        controller.analysis_finished.connect(self._finished)
        controller.analysis_failed.connect(lambda k, m: k == "invariance" and self.out.setText(html.escape(m)))
        self._html = ""
        self.reload()

    def refresh_status(self) -> None:
        """Label the shown sequence PREVIOUS once its base model or the data changed (review F-9)."""
        if self.result is not None and self._html:
            self.out.setText(stale_banner(self.ctl, self.result, "analysis") + self._html)

    def ordered(self) -> bool:
        m = self.ctl.model
        return bool(m is not None and m.options.ordered)

    def reload(self) -> None:
        from ...analysis.sem import invariance as I

        for cb in self.steps.values():
            self.steps_lay.removeWidget(cb)          # removed now (deleteLater alone keeps it until the event loop)
            cb.setParent(None)
            cb.deleteLater()
        self.steps = {}
        names = (I.STRUCTURAL_STEPS if self.family.currentData() == "structural" else
                 I.ORDERED_STEPS if self.ordered() else I.CONTINUOUS_STEPS)
        default = {"configural", "metric", "scalar", "thresholds", "loadings", "intercepts", "measurement",
                   "structural"}
        for n in names:
            cb = QCheckBox(n)
            cb.setChecked(n in default)
            self.steps[n] = cb
            self.steps_lay.addWidget(cb)
        self.param.setEnabled(self.ordered())
        self.releases.clear()
        m = self.ctl.model
        if m is not None:
            for p in m.params:
                txt = f"{p.lhs} ~ 1" if p.op == "~1" else f"{p.lhs} {p.op} {p.rhs}"
                if p.op in ("=~", "~1") or (p.op == "~~" and p.lhs == p.rhs and p.lhs not in m.latents()):
                    self.releases.addItem(txt)
            for n in m.observed():
                if not any(p.op == "~1" and p.lhs == n for p in m.params) and n in {p.rhs for p in m.params
                                                                                   if p.op == "=~"}:
                    self.releases.addItem(f"{n} ~ 1")
        m_ok = m is not None and bool(m.options.group)
        self.run_btn.setEnabled(m_ok)
        if not m_ok:
            self.out.setText("Choose a group variable for the model (Guided builder > Groups) first.")
        else:
            self.refresh_status()

    def spec(self) -> Any:
        from ...analysis.sem.invariance import InvarianceSpec

        return InvarianceSpec(family=self.family.currentData(),
                              steps=tuple(n for n, cb in self.steps.items() if cb.isChecked()),
                              releases=tuple(i.text() for i in self.releases.selectedItems()),
                              parameterization=self.param.currentData() if self.ordered() else "delta")

    def run(self) -> bool:
        try:
            spec = self.spec()
        except SemRefused as e:
            self.out.setText(html.escape(e.text()))
            return False
        self.out.setText("Fitting the sequence in R…")
        return self.ctl.run_invariance(spec)

    def _finished(self, kind: str, res: Any) -> None:
        if kind != "invariance":
            return
        from .results import cell_text

        self.result = res
        self._html = ""
        rec = res.values.get("refusal")
        if rec:
            self.out.setText(f"<b>Refused [{html.escape(rec.get('id', ''))}]</b> {html.escape(rec.get('reason', ''))}"
                             f": {html.escape(rec.get('detail', ''))}<br>Supported alternative: "
                             f"{html.escape(rec.get('alternative', ''))}")
            return
        self.tables = list(res.tables)
        parts = [f"<p><i>{html.escape(m)}</i></p>" for m in res.messages[:4]]
        for t in self.tables:
            parts.append(f"<h3>{html.escape(t.name)}</h3><table border='1' cellspacing='0' cellpadding='3'><tr>"
                         + "".join(f"<th>{html.escape(c)}</th>" for c in t.columns) + "</tr>"
                         + "".join("<tr>" + "".join(f"<td>{html.escape(cell_text(v, c))}</td>"
                                                    for v, c in zip(r, t.columns)) + "</tr>" for r in t.rows)
                         + f"</table><p><i>{html.escape(t.notes or '')}</i></p>")
        self._html = "".join(parts)
        self.refresh_status()
