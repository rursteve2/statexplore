"""Custom pooled contrasts / joint tests / margin decisions editor of the Pooled Analyses tab (v1.6.0 I07; closes
V150-MIGUI-02 / CF-04).

The editor is bound to ONE shown pooled result: its coefficient basis (stable R ids + display names), its fixed
analysis specification (locked: the rerun uses the stored spec, never the current form) and its confidence level.
Contrasts are structured rows (weights per coefficient id, null value, sidedness, optional margin decision); joint
tests select coefficients and / or defined contrasts and the method (D1 / D2); the multiplicity adjustment is chosen
for the contrast family. Nothing is computed here: the page reruns statexplore.mi.routes with the structured spec and
every statistic comes from statexplore.mi.contrasts. Validation refusals carry their stable ids.
"""
from __future__ import annotations

from typing import Any

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox, QDoubleSpinBox, QFormLayout, QGroupBox, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem,
    QPushButton, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

from ...core import numfmt
from ..widgets.refusal_note import RefusalNote

ALTERNATIVES = (("two.sided", "two-sided (H1: contrast != null)"), ("greater", "one-sided (H1: contrast > null)"),
                ("less", "one-sided (H1: contrast < null)"))
ADJUST = (("holm", "Holm (step-down, family-wise)"), ("bonferroni", "Bonferroni"), ("none", "none (unadjusted)"))
MARGINS = (("", "no margin decision"), ("noninferiority", "noninferiority"), ("equivalence", "equivalence (TOST)"))
COEF_KEYS = ("lm", "ancova", "lm_robust", "logistic", "glm_poisson", "glm_nb2", "glm_quasipoisson", "glm_gamma",
             "anova_oneway", "anova_factorial", "ordinal_reg", "multinom_reg", "mixed_lmm", "mixed_glmm")


def _spin(lo: float, hi: float, val: float, dec: int = 6, name: str = "") -> QDoubleSpinBox:
    w = QDoubleSpinBox()
    w.setDecimals(dec)
    w.setRange(lo, hi)
    w.setValue(val)
    if name:
        w.setAccessibleName(name)
    return w


def coding_text(ds: Any, spec: dict[str, Any]) -> str:
    """Explicit coding / reference statement for the categorical analysis variables (from the dataset metadata)."""
    if ds is None:
        return ""
    key = spec.get("production_key", "")
    names = [n for vs in (spec.get("variables") or {}).values() for n in vs]
    parts = []
    for n in dict.fromkeys(names):
        try:
            v = ds.var(n)
        except KeyError:
            continue
        if not v.is_categorical:
            continue
        levels = ds.levels(n)
        if not levels:
            continue
        ref = v.reference_level if v.reference_level in levels else levels[0]
        parts.append(f"{v.display_name}: reference {ds.level_label(n, ref)}")
    if not parts:
        return "Coding: numeric predictors only (each coefficient is a slope per unit)."
    if key in ("anova_oneway", "anova_factorial"):
        return ("Coding: sum-to-zero (contr.sum) for " + ", ".join(p.split(":")[0] for p in parts)
                + "; each coefficient is a deviation from the unweighted grand mean.")
    return "Coding: treatment (dummy) coding; " + "; ".join(parts) + " (a level coefficient compares it with the reference)."


class ContrastEditor(QGroupBox):
    def __init__(self, parent: QWidget | None = None):
        super().__init__("Custom contrasts, joint tests and margin decisions (pooled, I07)", parent)
        self.setAccessibleName("Custom pooled contrasts editor")
        self.basis: list[str] = []            # stable coefficient ids (R names) of the bound result
        self.display: list[str] = []
        self.bound_spec: dict[str, Any] | None = None
        self.bound_result_id: str | None = None
        self.level = 0.95
        self.contrasts: list[dict[str, Any]] = []
        self.joints: list[dict[str, Any]] = []
        v = QVBoxLayout(self)
        self.binding = QLabel("Run (or select) a pooled analysis of a regression route to define contrasts on its "
                              "coefficients.")
        self.binding.setWordWrap(True)
        self.binding.setTextFormat(Qt.PlainText)
        self.binding.setAccessibleName("Contrast editor binding")
        v.addWidget(self.binding)
        self.coding = QLabel("")
        self.coding.setWordWrap(True)
        self.coding.setTextFormat(Qt.PlainText)
        self.coding.setAccessibleName("Coding and reference levels")
        v.addWidget(self.coding)
        self.terms = QTableWidget(0, 3)
        self.terms.setHorizontalHeaderLabels(["coefficient", "stable id", "weight"])
        self.terms.setAccessibleName("Contrast weights per coefficient")
        self.terms.setMinimumHeight(140)
        v.addWidget(self.terms)
        f = QFormLayout()
        self.con_name = QLineEdit()
        self.con_name.setAccessibleName("Contrast label")
        self.con_name.setPlaceholderText("e.g. High - Low")
        f.addRow("Label", self.con_name)
        self.con_null = _spin(-1e9, 1e9, 0.0, name="Null value of the contrast")
        f.addRow("Null value", self.con_null)
        self.con_alt = QComboBox()
        self.con_alt.setAccessibleName("Alternative hypothesis of the contrast")
        for val, lab in ALTERNATIVES:
            self.con_alt.addItem(lab, val)
        f.addRow("Alternative", self.con_alt)
        self.margin_type = QComboBox()
        self.margin_type.setAccessibleName("Margin decision type")
        for val, lab in MARGINS:
            self.margin_type.addItem(lab, val)
        f.addRow("Margin decision", self.margin_type)
        self.margin = _spin(-1e9, 1e9, 0.0, name="Noninferiority margin")
        self.direction = QComboBox()
        self.direction.setAccessibleName("Which direction is better")
        self.direction.addItem("higher is better (H1: contrast > margin)", "higher_better")
        self.direction.addItem("lower is better (H1: contrast < margin)", "lower_better")
        mr = QHBoxLayout()
        mr.addWidget(QLabel("margin"))
        mr.addWidget(self.margin)
        mr.addWidget(self.direction)
        f.addRow("Noninferiority", mr)
        self.lower = _spin(-1e9, 1e9, -1.0, name="Lower equivalence margin")
        self.upper = _spin(-1e9, 1e9, 1.0, name="Upper equivalence margin")
        er = QHBoxLayout()
        er.addWidget(QLabel("lower"))
        er.addWidget(self.lower)
        er.addWidget(QLabel("upper"))
        er.addWidget(self.upper)
        f.addRow("Equivalence", er)
        self.alpha = _spin(0.001, 0.5, 0.05, dec=4, name="Alpha of the margin decision")
        f.addRow("Margin alpha", self.alpha)
        v.addLayout(f)
        br = QHBoxLayout()
        self.add_btn = QPushButton("Add contrast")
        self.add_btn.setAccessibleName("Add contrast")
        self.add_btn.clicked.connect(self.add_contrast)
        self.remove_btn = QPushButton("Remove selected")
        self.remove_btn.setAccessibleName("Remove selected contrast or joint test")
        self.remove_btn.clicked.connect(self.remove_selected)
        br.addWidget(self.add_btn)
        br.addWidget(self.remove_btn)
        br.addStretch(1)
        v.addLayout(br)
        self.con_list = QListWidget()
        self.con_list.setAccessibleName("Defined contrasts")
        self.con_list.setMaximumHeight(110)
        v.addWidget(QLabel("Defined contrasts"))
        v.addWidget(self.con_list)
        jf = QFormLayout()
        self.joint_rows = QListWidget()
        self.joint_rows.setAccessibleName("Rows of the joint test (coefficients and defined contrasts)")
        self.joint_rows.setMaximumHeight(120)
        jf.addRow("Joint test rows", self.joint_rows)
        self.joint_name = QLineEdit()
        self.joint_name.setAccessibleName("Joint test label")
        jf.addRow("Joint test label", self.joint_name)
        self.joint_method = QComboBox()
        self.joint_method.setAccessibleName("Joint test method")
        self.joint_method.addItem("D1 (pooled Wald, Li-Raghunathan-Rubin; Reiter df)", "D1")
        self.joint_method.addItem("D2 (combined per-imputation chi-square)", "D2")
        jf.addRow("Method", self.joint_method)
        v.addLayout(jf)
        self.joint_add = QPushButton("Add joint test")
        self.joint_add.setAccessibleName("Add joint test")
        self.joint_add.clicked.connect(self.add_joint)
        v.addWidget(self.joint_add)
        self.joint_list = QListWidget()
        self.joint_list.setAccessibleName("Defined joint tests")
        self.joint_list.setMaximumHeight(90)
        v.addWidget(self.joint_list)
        af = QFormLayout()
        self.adjust = QComboBox()
        self.adjust.setAccessibleName("Multiplicity adjustment of the contrast family")
        for val, lab in ADJUST:
            self.adjust.addItem(lab, val)
        af.addRow("Multiplicity (contrast family)", self.adjust)
        self.level_label = QLabel("")
        self.level_label.setAccessibleName("Confidence level of the contrasts")
        af.addRow("Confidence level", self.level_label)
        v.addLayout(af)
        self.run_btn = QPushButton("Run pooled analysis with these contrasts")
        self.run_btn.setAccessibleName("Run pooled analysis with these contrasts")
        v.addWidget(self.run_btn)
        self.note = RefusalNote("Run pooled analysis with these contrasts")
        v.addWidget(self.note)
        self.edit_note = RefusalNote("Contrast definition")
        v.addWidget(self.edit_note)
        self.clear()

    # ---- binding ---------------------------------------------------------------------------------------------------
    def clear(self) -> None:
        self.basis, self.display, self.bound_spec, self.bound_result_id = [], [], None, None
        self.contrasts, self.joints = [], []
        self.terms.setRowCount(0)
        self.con_list.clear()
        self.joint_list.clear()
        self.joint_rows.clear()
        self.coding.setText("")
        self.level_label.setText("")
        self.binding.setText("Run (or select) a pooled analysis of a regression route to define contrasts on its "
                             "coefficients.")
        self.edit_note.reset()

    def load(self, result: Any, rec: dict[str, Any], ds: Any) -> None:
        """Bind to a stored pooled result (its coefficient basis, spec and level). Contrasts already defined for the
        same basis and spec are kept (so a rerun result can be refined); otherwise cleared."""
        spec = dict(rec.get("spec") or {})
        terms = [t for t in rec.get("terms") or []]
        basis = [str(t.get("term_r")) for t in terms]
        same = basis == self.basis and self._core(spec) == self._core(self.bound_spec or {})
        keep_c, keep_j = (self.contrasts, self.joints) if same else ([], [])
        self.clear()
        if rec.get("status") not in ("ok", "warning") or spec.get("production_key") not in COEF_KEYS or not terms:
            self.binding.setText("The shown result has no pooled coefficient vector: custom contrasts are defined on "
                                 "a regression-type pooled result (ok / warning).")
            return
        self.bound_spec, self.bound_result_id = spec, getattr(result, "id", None)
        self.basis = basis
        self.display = [str(t.get("term")) for t in terms]
        self.level = float(rec.get("level", spec.get("level", 0.95)))
        self.level_label.setText(f"{numfmt.fmt_level(self.level)} (the analysis' level; a different level needs a new "
                                 "pooled analysis)")
        self.binding.setText(f"Bound to the pooled result of {spec.get('production_key')} (m = {rec.get('m')}); "
                             "the rerun uses exactly this stored analysis specification and imputation set.")
        self.coding.setText(coding_text(ds, spec))
        self.terms.setRowCount(len(basis))
        for i, (d, b) in enumerate(zip(self.display, basis)):
            a = QTableWidgetItem(d)
            a.setFlags(a.flags() & ~Qt.ItemIsEditable)
            c = QTableWidgetItem(b)
            c.setFlags(c.flags() & ~Qt.ItemIsEditable)
            self.terms.setItem(i, 0, a)
            self.terms.setItem(i, 1, c)
            self.terms.setCellWidget(i, 2, _spin(-1e6, 1e6, 0.0, name=f"weight of {d}"))
        self.contrasts, self.joints = list(keep_c), list(keep_j)
        self._refresh_lists()

    @staticmethod
    def _core(spec: dict[str, Any]) -> dict[str, Any]:
        return {k: v for k, v in spec.items() if k != "custom"}

    # ---- editing ---------------------------------------------------------------------------------------------------
    def weights(self) -> dict[str, float]:
        out = {}
        for i, b in enumerate(self.basis):
            w = self.terms.cellWidget(i, 2)
            if w is not None and w.value() != 0.0:
                out[b] = float(w.value())
        return out

    def set_weight(self, display_or_id: str, value: float) -> None:
        for i, (d, b) in enumerate(zip(self.display, self.basis)):
            if display_or_id in (d, b):
                self.terms.cellWidget(i, 2).setValue(value)
                return
        raise KeyError(display_or_id)

    def _refuse_edit(self, rid: str, detail: str) -> None:
        from ...core.refusals import lookup

        self.edit_note.refuse(rid, f"{lookup(rid).reason}: {detail}", self.add_btn)

    def add_contrast(self) -> bool:
        from ...core.refusals import Refused
        from ...mi import contrasts as C

        if not self.basis:
            return False
        cid = f"C{len(self.contrasts) + 1}"
        while any(c["id"] == cid for c in self.contrasts):
            cid += "b"
        entry: dict[str, Any] = {"id": cid, "label": self.con_name.text().strip() or cid, "weights": self.weights(),
                                 "null": float(self.con_null.value()), "alternative": self.con_alt.currentData(),
                                 "basis": list(self.basis)}
        mt = self.margin_type.currentData()
        if mt == "noninferiority":
            entry["margin"] = {"type": mt, "margin": float(self.margin.value()),
                               "direction": self.direction.currentData(), "alpha": float(self.alpha.value())}
        elif mt == "equivalence":
            entry["margin"] = {"type": mt, "lower": float(self.lower.value()), "upper": float(self.upper.value()),
                               "alpha": float(self.alpha.value())}
        try:
            C.normalize(self.contrasts + [entry], [], self.adjust.currentData(), self.level)
        except Refused as r:
            self._refuse_edit(r.rid, r.detail)
            return False
        self.edit_note.reset()
        self.contrasts.append(entry)
        self.con_name.clear()
        for i in range(len(self.basis)):
            self.terms.cellWidget(i, 2).setValue(0.0)
        self._refresh_lists()
        return True

    def add_joint(self) -> bool:
        from ...core.refusals import Refused
        from ...mi import contrasts as C

        rows = [self.joint_rows.item(i).data(Qt.UserRole) for i in range(self.joint_rows.count())
                if self.joint_rows.item(i).checkState() == Qt.Checked]
        jid = f"J{len(self.joints) + 1}"
        while any(j["id"] == jid for j in self.joints):
            jid += "b"
        entry = {"id": jid, "label": self.joint_name.text().strip() or jid, "method": self.joint_method.currentData(),
                 "rows": rows}
        try:
            C.normalize([], [entry], self.adjust.currentData(), self.level)
        except Refused as r:
            self.edit_note.refuse(r.rid, f"{r.reason}: {r.detail}", self.joint_add)
            return False
        self.edit_note.reset()
        self.joints.append(entry)
        self.joint_name.clear()
        self._refresh_lists()
        return True

    def remove_selected(self) -> None:
        """Remove the selected contrast (and any joint test using it), else the selected joint test."""
        it = self.con_list.currentItem()
        if it is not None and it.isSelected():
            key = it.data(Qt.UserRole)
            self.contrasts = [c for c in self.contrasts if c["id"] != key]
            self.joints = [j for j in self.joints if key not in j["rows"]]
        else:
            it = self.joint_list.currentItem()
            if it is not None and it.isSelected():
                key = it.data(Qt.UserRole)
                self.joints = [j for j in self.joints if j["id"] != key]
        self._refresh_lists()

    def _refresh_lists(self) -> None:
        self.con_list.clear()
        for c in self.contrasts:
            w = ", ".join(f"{numfmt.fmt_param(v)} x {self.display[self.basis.index(k)] if k in self.basis else k}"
                          for k, v in c["weights"].items())
            extra = ""
            if c.get("margin"):
                mg = c["margin"]
                extra = (f"; {mg['type']} margin {numfmt.fmt_param(mg['margin'])}" if mg["type"] == "noninferiority"
                         else f"; equivalence [{numfmt.fmt_param(mg['lower'])}, {numfmt.fmt_param(mg['upper'])}]")
            it = QListWidgetItem(f"{c['id']} {c['label']}: {w}; null {numfmt.fmt_param(c['null'])}; "
                                 f"{c['alternative']}{extra}")
            it.setData(Qt.UserRole, c["id"])
            self.con_list.addItem(it)
        self.joint_list.clear()
        for j in self.joints:
            it = QListWidgetItem(f"{j['id']} {j['label']}: {j['method']} of {', '.join(j['rows'])}")
            it.setData(Qt.UserRole, j["id"])
            self.joint_list.addItem(it)
        checked = {self.joint_rows.item(i).data(Qt.UserRole) for i in range(self.joint_rows.count())
                   if self.joint_rows.item(i).checkState() == Qt.Checked}
        self.joint_rows.clear()
        for d, b in zip(self.display, self.basis):
            it = QListWidgetItem(f"coefficient {d}")
            it.setData(Qt.UserRole, b)
            it.setFlags(it.flags() | Qt.ItemIsUserCheckable)
            it.setCheckState(Qt.Checked if b in checked else Qt.Unchecked)
            self.joint_rows.addItem(it)
        for c in self.contrasts:
            it = QListWidgetItem(f"contrast {c['id']} {c['label']}")
            it.setData(Qt.UserRole, c["id"])
            it.setFlags(it.flags() | Qt.ItemIsUserCheckable)
            it.setCheckState(Qt.Checked if c["id"] in checked else Qt.Unchecked)
            self.joint_rows.addItem(it)

    def check_row(self, key: str, on: bool = True) -> None:
        for i in range(self.joint_rows.count()):
            it = self.joint_rows.item(i)
            if key in (it.data(Qt.UserRole), it.text().split(" ", 1)[-1]):
                it.setCheckState(Qt.Checked if on else Qt.Unchecked)
                return
        raise KeyError(key)

    def custom(self) -> tuple[list[dict[str, Any]], list[dict[str, Any]], str]:
        return [dict(c) for c in self.contrasts], [dict(j) for j in self.joints], self.adjust.currentData()
