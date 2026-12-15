"""v1.6.0 D03: Longitudinal inspector and long -> wide restructuring (Mixed & Longitudinal Models page).

Everything is declared: person key (optionally nested in a group), time variable and its coding (numeric with units,
datetime with units and origin, ordered visits listed in order), value variables, aggregation (none by default).
The inspector only reports; restructuring shows a preview and builds a NEW dataset after explicit confirmation, with
the mapping and the structurally absent cells recorded as provenance."""
from __future__ import annotations

from typing import Any

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFormLayout, QHBoxLayout, QLabel, QLineEdit, QListWidget,
    QListWidgetItem, QMessageBox, QPushButton, QTextBrowser, QVBoxLayout, QWidget,
)

from ..core.dataset import Dataset
from ..core.derive import DeriveRefused


class LongitudinalInspectorDialog(QDialog):
    def __init__(self, ds: Dataset, parent: QWidget | None = None):
        super().__init__(parent)
        self.ds = ds
        self.result_dataset: Dataset | None = None
        self.setWindowTitle("Longitudinal inspector / long → wide")
        self.resize(720, 720)
        lay = QVBoxLayout(self)
        form = QFormLayout()
        self.person = QComboBox()
        self.group = QComboBox()
        self.group.addItem("(none)", None)
        self.time = QComboBox()
        for v in ds.variables.values():
            for box in (self.person, self.group, self.time):
                box.addItem(v.display_name, v.name)
        self.nested = QCheckBox("Person ids are local to the group (nested: key = group + person)")
        self.kind = QComboBox()
        for k, t in (("numeric", "Numeric time (declare units)"), ("datetime", "Date / time (units and origin)"),
                     ("ordered_visit", "Ordered visits (list them in order)")):
            self.kind.addItem(t, k)
        self.units = QLineEdit("days")
        self.origin = QLineEdit()
        self.origin.setPlaceholderText("ISO origin for dates, e.g. 2025-01-01")
        self.levels = QLineEdit()
        self.levels.setPlaceholderText("ordered visits, e.g. 1, 2, 3, 4, 5")
        self.aggregate = QComboBox()
        self.aggregate.addItem("None: refuse duplicate (person, time) cells", None)
        for k in ("mean", "first", "last"):
            self.aggregate.addItem(f"Aggregate duplicates: {k} (recorded)", k)
        form.addRow("Person key", self.person)
        form.addRow("Group (optional)", self.group)
        form.addRow("", self.nested)
        form.addRow("Time variable", self.time)
        form.addRow("Time coding", self.kind)
        form.addRow("Units", self.units)
        form.addRow("Origin", self.origin)
        form.addRow("Visits", self.levels)
        form.addRow("Duplicates", self.aggregate)
        lay.addLayout(form)
        lay.addWidget(QLabel("Value variables (time-varying):"))
        self.values = QListWidget()
        for v in ds.variables.values():
            it = QListWidgetItem(v.display_name)
            it.setData(Qt.UserRole, v.name)
            it.setFlags(it.flags() | Qt.ItemIsUserCheckable)
            it.setCheckState(Qt.Unchecked)
            self.values.addItem(it)
        lay.addWidget(self.values, 1)
        row = QHBoxLayout()
        self.inspect_btn = QPushButton("Inspect")
        self.inspect_btn.clicked.connect(self.run_inspect)
        self.wide_btn = QPushButton("Restructure long → wide…")
        self.wide_btn.clicked.connect(self.run_wide)
        row.addWidget(self.inspect_btn)
        row.addWidget(self.wide_btn)
        row.addStretch()
        lay.addLayout(row)
        self.report = QTextBrowser()
        lay.addWidget(self.report, 1)
        close = QDialogButtonBox(QDialogButtonBox.Close)
        close.rejected.connect(self.reject)
        lay.addWidget(close)

    def _values(self) -> list[str]:
        return [self.values.item(i).data(Qt.UserRole) for i in range(self.values.count())
                if self.values.item(i).checkState() == Qt.Checked]

    def coding(self) -> Any:
        from ..core.structure import TimeCoding

        kind = self.kind.currentData()
        levels = None
        if kind == "ordered_visit":
            levels = []
            for t in self.levels.text().split(","):
                t = t.strip()
                if t:
                    try:
                        levels.append(float(t) if "." in t else int(t))
                    except ValueError:
                        levels.append(t)
        tc = TimeCoding(kind, units=self.units.text().strip(), origin=self.origin.text().strip() or None,
                        levels=levels, continuous=kind != "ordered_visit")
        tc.validate()
        return tc

    def spec(self) -> Any:
        from ..core.structure import LongToWideSpec

        return LongToWideSpec([self.person.currentData()], self.time.currentData(), self._values(), self.coding(),
                              self.aggregate.currentData(), group=self.group.currentData(),
                              nested=self.nested.isChecked())

    def run_inspect(self) -> None:
        from ..analysis.structure_checks import inspect

        try:
            s = self.spec()
            rep = inspect(self.ds, s.person, s.time, s.values, group=s.group, nested=s.nested, coding=s.time_coding)
        except DeriveRefused as e:
            self.report.setPlainText(f"Refused: {e}")
            return
        except Exception as e:  # noqa: BLE001 - a malformed declaration is reported, never guessed around
            self.report.setPlainText(f"Cannot inspect: {e}")
            return
        self.report.setPlainText("\n".join(rep.lines()))

    def run_wide(self) -> None:
        from ..core.structure import long_to_wide

        try:
            new = long_to_wide(self.ds, self.spec())
        except DeriveRefused as e:
            self.report.setPlainText(f"Refused: {e}")
            return
        prov = new.provenance[-1]
        text = (f"Preview: {len(new.raw)} rows (one per person) × {len(new.variables)} columns from "
                f"{prov['n_source_rows']} long rows; {len(prov['absent'])} structurally absent cell(s) recorded; "
                f"aggregation: {prov['aggregate'] or 'none'}. The current project is not changed.")
        if QMessageBox.question(self, "Restructure long → wide", text + "\n\nCreate the wide dataset?") \
                != QMessageBox.Yes:
            return
        self.result_dataset = long_to_wide(self.ds, self.spec(), confirmed=True)
        self.accept()
