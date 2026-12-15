"""Dialogs for creating derived variables and row filters (spec-based, no free-text code)."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox, QFormLayout, QHBoxLayout, QLabel,
    QLineEdit, QListWidget, QListWidgetItem, QPushButton, QSpinBox, QStackedWidget, QTableWidget,
    QTableWidgetItem, QVBoxLayout, QWidget,
)

from ..core.dataset import Dataset
from ..core.derive import DERIVE_OPS, FILTER_OPS, VALUELESS_FILTER_OPS, DerivedSpec, FilterSpec
from ..core.variables import Measure, Storage
from .models import fmt


class DeriveDialog(QDialog):
    def __init__(self, ds: Dataset, parent: QWidget | None = None):
        super().__init__(parent)
        self.ds = ds
        self.setWindowTitle("New derived variable")
        self.resize(560, 620)
        lay = QVBoxLayout(self)
        form = QFormLayout()
        self.name = QLineEdit()
        self.label = QLineEdit()
        self.label.setPlaceholderText("(optional — defaults to a description of the formula)")
        self.op = QComboBox()
        for key, text in DERIVE_OPS.items():
            # scale scores come from a confirmed definition (Scale Development); factor scores from a stored EFA
            # solution (Factor Analysis workspace, "Save scores as variables")
            if key not in ("scale_score", "factor_score"):
                self.op.addItem(text, key)
        self.measure = QComboBox()
        self.measure.addItems([m.value for m in Measure])
        form.addRow("New variable name", self.name)
        form.addRow("Label", self.label)
        form.addRow("Operation", self.op)
        form.addRow("Measurement level of result", self.measure)
        lay.addLayout(form)

        lay.addWidget(QLabel("Source variable(s) — numeric codes are used:"))
        self.sources = QListWidget()
        for v in ds.variables.values():
            if v.storage is Storage.NUMERIC:
                it = QListWidgetItem(f"{v.display_name}  ·  {v.label[:60]}" if v.label else v.display_name)
                it.setData(Qt.UserRole, v.name)
                it.setFlags(it.flags() | Qt.ItemIsUserCheckable)
                it.setCheckState(Qt.Unchecked)
                self.sources.addItem(it)
        lay.addWidget(self.sources, 1)

        self.params = QStackedWidget()
        self.p_none = QLabel("")
        self.min_valid = QSpinBox()
        self.min_valid.setRange(1, 100)
        mv = QWidget()
        QFormLayout(mv).addRow("Minimum valid items", self.min_valid)
        self.cutoff = QDoubleSpinBox()
        self.cutoff.setRange(-1e12, 1e12)
        self.cutoff.setDecimals(4)
        self.strict = QCheckBox("Strictly greater than cutoff (otherwise ≥)")
        bz = QWidget()
        bf = QFormLayout(bz)
        bf.addRow("Cutoff", self.cutoff)
        bf.addRow("", self.strict)
        rc = QWidget()
        rl = QVBoxLayout(rc)
        self.recode = QTableWidget(0, 2)
        self.recode.setHorizontalHeaderLabels(["Old value", "New value (blank = missing)"])
        add = QPushButton("Add row")
        add.clicked.connect(lambda: self.recode.insertRow(self.recode.rowCount()))
        self.keep_other = QCheckBox("Keep values not listed (otherwise set them missing)")
        self.keep_other.setChecked(True)
        rl.addWidget(self.recode)
        rl.addWidget(add)
        rl.addWidget(self.keep_other)
        # v1.6.0 D02: reverse scoring with the DECLARED item range (never the observed range)
        rv = QWidget()
        rf = QFormLayout(rv)
        self.rev_min, self.rev_max = QDoubleSpinBox(), QDoubleSpinBox()
        for sp, val in ((self.rev_min, 1.0), (self.rev_max, 5.0)):
            sp.setRange(-1e9, 1e9)
            sp.setDecimals(4)
            sp.setValue(val)
        rf.addRow("Declared minimum of the item", self.rev_min)
        rf.addRow("Declared maximum of the item", self.rev_max)
        rf.addRow(QLabel("x' = min + max − x; values outside the range become missing and are flagged."))
        # v1.6.0 D04: grouping key, grand-mean weighting and explicit eligible rows
        cw = QWidget()
        cf = QFormLayout(cw)
        self.group_var = QComboBox()
        self.group_var.addItem("(none)", None)
        for v in ds.variables.values():
            self.group_var.addItem(v.display_name, v.name)
        self.weight = QComboBox()
        self.weight.addItem("Observation-weighted (mean over eligible rows)", "observation")
        self.weight.addItem("Person-weighted (mean of the group means)", "person")
        self.use_filters = QCheckBox("Eligible rows = the current row filters (recorded with the variable)")
        self.use_filters.setChecked(bool(ds.filters))
        cf.addRow("Person / cluster variable", self.group_var)
        cf.addRow("Grand mean", self.weight)
        cf.addRow("", self.use_filters)
        note = QLabel("Values are defined on the eligible rows only. A model fitted on other rows is refused "
                      "[d04.center.stale_sample] until the variable is re-derived.")
        note.setWordWrap(True)
        cf.addRow(note)
        for w in (self.p_none, mv, bz, rc, rv, cw):
            self.params.addWidget(w)
        lay.addWidget(self.params)
        self.op.currentIndexChanged.connect(self._op_changed)
        self._op_changed()

        self.error = QLabel()
        self.error.setStyleSheet("color:#c62828")
        self.error.setWordWrap(True)
        lay.addWidget(self.error)
        btns = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        btns.accepted.connect(self._accept)
        btns.rejected.connect(self.reject)
        lay.addWidget(btns)
        self.spec: DerivedSpec | None = None

    def _op_changed(self) -> None:
        op = self.op.currentData()
        self.params.setCurrentIndex({"mean_items": 1, "binarize": 2, "recode": 3, "reverse": 4, "group_mean": 5,
                                     "center_grand": 5, "center_within": 5, "between_grand": 5}.get(op, 0))
        self.measure.setCurrentText("nominal" if op in ("binarize", "recode") else "continuous")

    def _checked(self) -> list[str]:
        return [self.sources.item(i).data(Qt.UserRole) for i in range(self.sources.count())
                if self.sources.item(i).checkState() == Qt.Checked]

    def _accept(self) -> None:
        op = self.op.currentData()
        params: dict = {}
        if op == "mean_items":
            params["min_valid"] = self.min_valid.value()
        elif op == "binarize":
            params = {"cutoff": self.cutoff.value(), "strict": self.strict.isChecked()}
        elif op == "recode":
            mapping = []
            for r in range(self.recode.rowCount()):
                old = self.recode.item(r, 0)
                new = self.recode.item(r, 1)
                if old is None or not old.text().strip():
                    continue
                try:
                    o = float(old.text())
                    n = float(new.text()) if new is not None and new.text().strip() else None
                except ValueError:
                    self.error.setText(f"Row {r + 1}: values must be numeric codes.")
                    return
                mapping.append([o, n])
            params = {"mapping": mapping, "keep_other": self.keep_other.isChecked()}
        elif op == "reverse":
            params = {"min": self.rev_min.value(), "max": self.rev_max.value()}
        elif op in ("group_mean", "center_grand", "center_within", "between_grand"):
            params = {"eligible": [f.to_dict() for f in self.ds.filters] if self.use_filters.isChecked() else []}
            if self.group_var.currentData():
                params["group"] = self.group_var.currentData()
            if op in ("center_grand", "between_grand"):
                params["weight"] = self.weight.currentData()
        self.spec = DerivedSpec(name=self.name.text().strip(), op=op, sources=self._checked(), params=params,
                                label=self.label.text().strip())
        self.measure_value = Measure(self.measure.currentText())
        self.accept()


class FilterDialog(QDialog):
    def __init__(self, ds: Dataset, parent: QWidget | None = None):
        super().__init__(parent)
        self.ds = ds
        self.setWindowTitle("Add row filter")
        self.resize(480, 260)
        lay = QVBoxLayout(self)
        form = QFormLayout()
        self.var = QComboBox()
        for v in ds.variables.values():
            if v.storage is not Storage.DATETIME:
                self.var.addItem(v.display_name, v.name)
        self.op = QComboBox()
        for key, text in FILTER_OPS.items():
            self.op.addItem(text, key)
        self.value = QLineEdit()
        self.value.setPlaceholderText("value, or comma-separated values for 'is one of'")
        form.addRow("Keep rows where", self.var)
        form.addRow("", self.op)
        form.addRow("Value", self.value)
        lay.addLayout(form)
        self.hint = QLabel()
        self.hint.setWordWrap(True)
        self.hint.setObjectName("hint")
        lay.addWidget(self.hint)
        lay.addWidget(QLabel("Rows where the variable is missing are dropped by comparisons."))
        note = QLabel("This changes the rows used by NEW analyses. Existing results and searches are not changed; "
                      "they keep a record of their own rows and filters.")
        note.setWordWrap(True)
        note.setObjectName("hint")
        lay.addWidget(note)
        btns = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        btns.accepted.connect(self._accept)
        btns.rejected.connect(self.reject)
        lay.addWidget(btns)
        self.var.currentIndexChanged.connect(self._hint)
        self.op.currentIndexChanged.connect(lambda: self.value.setEnabled(self.op.currentData() not in VALUELESS_FILTER_OPS))
        self._hint()
        self.spec: FilterSpec | None = None

    def _hint(self) -> None:
        name = self.var.currentData()
        if not name:
            return
        v = self.ds.var(name)
        if v.is_categorical:
            levels = self.ds.levels(name)[:30]
            self.hint.setText("Codes: " + ", ".join(f"{fmt(c)} = {self.ds.level_label(name, c)}" for c in levels))
        else:
            col = self.ds.analysis_column(name).dropna()
            self.hint.setText(f"Range: {fmt(col.min())} to {fmt(col.max())}" if len(col) else "")

    def _accept(self) -> None:
        name, op = self.var.currentData(), self.op.currentData()
        numeric = self.ds.var(name).storage is Storage.NUMERIC
        raw = [p.strip() for p in self.value.text().split(",") if p.strip()]
        try:
            vals = [float(x) for x in raw] if numeric else raw
        except ValueError:
            self.hint.setText("<span style='color:#c62828'>Enter numeric codes for this variable.</span>")
            return
        if op in VALUELESS_FILTER_OPS:
            value = None
        elif op in ("in", "not_in"):
            value = vals
        else:
            value = vals[0] if vals else None
        self.spec = FilterSpec(variable=name, op=op, value=value)
        self.accept()


class ConfirmDeriveDialog(QDialog):
    """D01: preview of a derivation (first rows of the sources and of the result, counts, declared flags) before
    anything is added; accepting records the user's confirmation in the lineage node."""

    def __init__(self, ds: Dataset, spec: DerivedSpec, values, flags: list[dict], parent: QWidget | None = None):
        super().__init__(parent)
        from ..core.lineage import spec_inputs

        self.setWindowTitle(f"Confirm derived variable — {spec.name}")
        self.resize(620, 480)
        lay = QVBoxLayout(self)
        n_ok = int(values.notna().sum())
        head = QLabel(f"<b>{spec.name}</b> = {spec.describe()}<br>Operation: {DERIVE_OPS.get(spec.op, spec.op)}<br>"
                      f"Sources: {', '.join(ds.var(s).display_name for s in spec_inputs(spec))}<br>"
                      f"Values: {n_ok} of {len(values)} rows defined, {len(values) - n_ok} missing. "
                      "The imported data are not changed; a lineage record (sources, settings, digests, time and "
                      "your confirmation) is stored with the project.")
        head.setTextFormat(Qt.RichText)
        head.setWordWrap(True)
        lay.addWidget(head)
        for f in flags:
            w = QLabel(f"Flag: {f.get('detail', '')} [{f['id']}]")
            w.setWordWrap(True)
            w.setStyleSheet("color:#8a5a00")
            lay.addWidget(w)
        cols = spec_inputs(spec)
        self.preview = QTableWidget(min(12, len(values)), len(cols) + 1)
        self.preview.setHorizontalHeaderLabels([ds.var(c).display_name for c in cols] + [spec.name])
        for r, idx in enumerate(values.index[:12]):
            for c, name in enumerate(cols):
                self.preview.setItem(r, c, QTableWidgetItem(fmt(ds.analysis_column(name).loc[idx])))
            self.preview.setItem(r, len(cols), QTableWidgetItem(fmt(values.loc[idx])))
        lay.addWidget(self.preview, 1)
        btns = QDialogButtonBox()
        btns.addButton("Confirm and add", QDialogButtonBox.AcceptRole)
        btns.addButton(QDialogButtonBox.Cancel)
        btns.accepted.connect(self.accept)
        btns.rejected.connect(self.reject)
        lay.addWidget(btns)


class LineageDialog(QDialog):
    """D01 lineage panel: every derived variable with its version, operation, sources, status (current / stale /
    untracked, with reasons), confirmation and time; stale variables are re-derived only on an explicit action."""

    def __init__(self, ds: Dataset, parent: QWidget | None = None, on_change=None, state=None):
        super().__init__(parent)
        self.ds, self.on_change, self.state = ds, on_change, state
        self.ctx = state.context() if state is not None else None
        self.setWindowTitle("Derived-variable lineage")
        self.resize(900, 460)
        lay = QVBoxLayout(self)
        intro = QLabel("Each derived variable records its sources, settings, digests and your confirmation. A source "
                       "change marks it <b>stale</b>: it is never refreshed silently and new analyses refuse it "
                       "[d01.derive.stale_source] until you re-derive it (a new version; earlier results keep their "
                       "values).")
        intro.setWordWrap(True)
        intro.setTextFormat(Qt.RichText)
        lay.addWidget(intro)
        self.table = QTableWidget(0, 8)
        self.table.setHorizontalHeaderLabels(["Variable", "Version", "Operation", "Sources", "Status", "Reasons",
                                              "Confirmed", "Created (UTC)"])
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        lay.addWidget(self.table, 1)
        row = QHBoxLayout()
        self.rederive_btn = QPushButton("Re-derive selected (new version)…")
        self.rederive_btn.clicked.connect(self._rederive)
        self.history = QLabel()
        self.history.setWordWrap(True)
        row.addWidget(self.rederive_btn)
        row.addStretch()
        lay.addLayout(row)
        lay.addWidget(self.history)
        close = QDialogButtonBox(QDialogButtonBox.Close)
        close.rejected.connect(self.reject)
        lay.addWidget(close)
        self.table.itemSelectionChanged.connect(self._selected)
        self.refresh()

    def refresh(self) -> None:
        from ..core.lineage import spec_inputs

        ds = self.ds
        names = list(ds.derived)
        self.table.setRowCount(len(names))
        for r, name in enumerate(names):
            st, why = ds.lineage_status(name)
            node = ds.lineage.node(name)
            cells = [ds.var(name).display_name, str(node.version) if node else "-", ds.derived[name].op,
                     ", ".join(spec_inputs(ds.derived[name])), st, "; ".join(why),
                     ("yes" if node.confirmed_by_user else "no") if node else "-", node.created if node else "-"]
            for c, text in enumerate(cells):
                it = QTableWidgetItem(text)
                it.setData(Qt.UserRole, name)
                self.table.setItem(r, c, it)
        self.table.resizeColumnsToContents()
        self._selected()

    def _current(self) -> str | None:
        it = self.table.item(self.table.currentRow(), 0) if self.table.currentRow() >= 0 else None
        return it.data(Qt.UserRole) if it else None

    def _selected(self) -> None:
        name = self._current()
        self.rederive_btn.setEnabled(name is not None)
        if name is None:
            self.history.setText("")
            return
        hist = self.ds.lineage.history(name)
        self.history.setText("History: " + ("; ".join(
            f"v{n.version} {n.op} ({n.created}, output {n.output_digest[:12]}…)" for n in hist) or "none recorded"))

    def _rederive(self) -> None:
        from PySide6.QtWidgets import QMessageBox

        from ..core.dataset import DatasetError

        name = self._current()
        if name is None:
            return
        try:
            values, _s, flags = self.ds.preview_derived(self.ds.derived[name], keep=name)
        except DatasetError as e:
            QMessageBox.warning(self, "Re-derive", str(e))
            return
        dlg = ConfirmDeriveDialog(self.ds, self.ds.derived[name], values, flags, self)
        if dlg.exec() != QDialog.Accepted:
            return
        if self.state is not None:                 # a project switch while the dialog was open: refuse visibly
            from .isolation import confirm_still

            if not confirm_still(self, "Re-derive", self.state, self.ctx, self.ds):
                self.reject()
                return
        try:
            self.ds.rederive(name, confirmed=True)
        except DatasetError as e:
            QMessageBox.warning(self, "Re-derive", str(e))
            return
        if self.on_change:
            self.on_change()
        self.refresh()
