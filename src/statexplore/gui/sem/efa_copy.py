"""v1.7.0 A01 (integ): the explicit EFA -> CFA assignment dialog (analysis.sem.cfa_copy).

Every EFA item gets an explicit choice - a factor or "exclude" - before the copy is made; the stored suggestion
(largest absolute pattern loading) is only shown, and "Use the suggestion" fills it in visibly for the user to check.
Factor names are editable. Items keep their names and codes (no recoding, no reverse-scoring)."""
from __future__ import annotations

import html
from typing import Any

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox, QDialog, QDialogButtonBox, QFormLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton, QTableWidget,
    QTableWidgetItem, QVBoxLayout, QWidget,
)

from ...analysis.sem import cfa_copy as CC
from ...analysis.sem.refusals import SemRefused

CHOOSE, EXCLUDE = "__choose__", "__exclude__"


class EfaCopyDialog(QDialog):
    def __init__(self, result: Any, ds: Any, parent: QWidget | None = None):
        super().__init__(parent)
        self.setWindowTitle("Copy EFA to CFA / SEM")
        self.result, self.ds, self.model = result, ds, None
        self.pat = CC.efa_pattern(result)
        lay = QVBoxLayout(self)
        lay.addWidget(QLabel(f"EFA: {html.escape(result.title)} ({self.pat['m']} factors, rotation "
                             f"{self.pat.get('rotation')}). {self.pat['suggestion_note']}."))
        names = QWidget()
        nf = QFormLayout(names)
        self.names: list[QLineEdit] = []
        for k in range(self.pat["m"]):
            e = QLineEdit(f"F{k + 1}")
            e.setAccessibleName(f"Name of factor {k + 1}")
            e.textChanged.connect(lambda _t: self._relabel())
            self.names.append(e)
            nf.addRow(f"Factor {k + 1}", e)
        lay.addWidget(names)
        self.table = QTableWidget(len(self.pat["items"]), 3 + self.pat["m"])
        self.table.setHorizontalHeaderLabels(["item"] + [f"F{k + 1} loading" for k in range(self.pat["m"])]
                                             + ["suggested", "your choice"])
        self.choice: dict[str, QComboBox] = {}
        sug = {it: f for f, its in self.pat["suggested"].items() for it in its}
        for i, (it, row) in enumerate(zip(self.pat["items"], self.pat["pattern"])):
            self.table.setItem(i, 0, QTableWidgetItem(it))
            for k, v in enumerate(row):
                self.table.setItem(i, 1 + k, QTableWidgetItem(f"{v:.3f}" if isinstance(v, (int, float)) else ""))
            self.table.setItem(i, 1 + self.pat["m"], QTableWidgetItem(sug.get(it, "")))
            c = QComboBox()
            c.setAccessibleName(f"Factor of {it}")
            self.choice[it] = c
            self.table.setCellWidget(i, 2 + self.pat["m"], c)
        self._relabel()
        lay.addWidget(self.table, 1)
        row = QHBoxLayout()
        b = QPushButton("Use the suggestion")
        b.setToolTip("Fill in the suggested factor of every item (shown here for you to check before copying)")
        b.clicked.connect(self.use_suggestion)
        row.addWidget(b)
        row.addStretch()
        lay.addLayout(row)
        self.note = QLabel("")
        self.note.setWordWrap(True)
        self.note.setStyleSheet("color: #b71c1c")
        lay.addWidget(self.note)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.button(QDialogButtonBox.Ok).setText("Copy to CFA / SEM")
        bb.accepted.connect(self.try_accept)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)
        self.resize(760, 520)

    def _relabel(self) -> None:
        for it, c in self.choice.items():
            keep = c.currentData()
            c.blockSignals(True)
            c.clear()
            c.addItem("(choose)", CHOOSE)
            for k, e in enumerate(self.names):
                c.addItem(e.text().strip() or f"F{k + 1}", k)
            c.addItem("exclude from the CFA", EXCLUDE)
            c.setCurrentIndex(max(0, c.findData(keep)))
            c.blockSignals(False)

    def use_suggestion(self) -> None:
        for f, its in self.pat["suggested"].items():
            k = int(f[1:]) - 1
            for it in its:
                self.choice[it].setCurrentIndex(self.choice[it].findData(k))

    def set_choice(self, item: str, factor: int | None) -> None:
        self.choice[item].setCurrentIndex(self.choice[item].findData(EXCLUDE if factor is None else factor))

    def assignment(self) -> tuple[dict[str, list[str]], tuple[str, ...]]:
        out: dict[str, list[str]] = {}
        excluded = []
        for it, c in self.choice.items():
            d = c.currentData()
            if d == EXCLUDE:
                excluded.append(it)
            elif d != CHOOSE:
                out.setdefault(self.names[d].text().strip(), []).append(it)
        return out, tuple(excluded)

    def build(self) -> Any:
        a, ex = self.assignment()
        return CC.copy_efa_to_cfa(self.result, self.ds, a, excluded=ex)

    def try_accept(self) -> None:
        try:
            self.model = self.build()
        except SemRefused as e:
            self.note.setText(e.text())
            return
        self.accept()
