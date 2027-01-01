"""Consistent result actions (W1.09 B-09): the same action names and order on every result surface, each disabled
action with its reason (tooltip, accessible description and a visible line for keyboard users), and a sortable table
view with copy / export of the stored values.

Copy and export write the stored (unrounded) values, never the display formatting: what is pasted or exported can be
checked against the result record.
"""
from __future__ import annotations

from typing import Callable

from PySide6.QtCore import Qt
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QAbstractItemView, QComboBox, QDialog, QDialogButtonBox, QHBoxLayout, QLabel, QPushButton, QTableView,
    QVBoxLayout, QWidget,
)

import pandas as pd

from ...core.schema import AnalysisResult, Table


class ResultActions(QWidget):
    """A row of push buttons with explicit enabled / disabled-reason state."""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        from .layout import FlowLayout

        self.row = FlowLayout()       # EXT-A5-05: the buttons wrap onto a second line in a narrow panel
        lay.addLayout(self.row)
        from .refusal_note import RefusalNote

        self.reasons = RefusalNote("Result actions")       # A08: visible, focusable reasons with stable ids
        lay.addWidget(self.reasons)
        self.buttons: dict[str, QPushButton] = {}
        self.help: dict[str, str] = {}
        self.why: dict[str, str] = {}

    def add(self, key: str, label: str, help_text: str, slot: Callable[[], None],
            button: QPushButton | None = None) -> QPushButton:
        btn = button or QPushButton(label)
        btn.setText(label)
        btn.clicked.connect(lambda *_: slot())
        self.buttons[key] = btn
        self.help[key] = help_text
        self.row.addWidget(btn)
        self.set_state(key, True)
        return btn

    def set_state(self, key: str, enabled: bool, reason: str = "", ref_id: str = "") -> None:
        """Enable `key`, or disable it with the reason it is unavailable and its stable refusal id (A08: registry
        UI_REFUSALS) - never a silent grey button."""
        btn = self.buttons[key]
        if not enabled and not (reason and ref_id):
            raise ValueError(f"action {key!r} disabled without a reason and refusal id")
        btn.setEnabled(enabled)
        self.why[key] = "" if enabled else reason
        tip = self.help[key] if enabled else f"Unavailable: {reason}"
        btn.setToolTip(tip)
        if enabled:
            self.reasons.allow(btn, description=tip)
        else:
            self.reasons.refuse(ref_id, reason, btn, prefix=btn.text().rstrip("…"))

    def reason(self, key: str) -> str:
        return self.why.get(key, "")


def table_frame(t: Table) -> pd.DataFrame:
    df = pd.DataFrame(t.rows, columns=list(t.columns))
    if t.row_names:
        name = "row"
        while name in df.columns:
            name = "_" + name
        df.insert(0, name, list(t.row_names) + [""] * (len(df) - len(t.row_names)))
    return df


def table_csv(t: Table) -> str:
    from ...export.safe_text import csv_text

    head = [str(c) for c in table_frame(t).columns]                 # headers are data-derived too (AUD14-03)
    return csv_text([head] + [                                    # the stored cells (no pandas dtype coercion)
        ([t.row_names[i] if i < len(t.row_names) else ""] if t.row_names else []) + list(row)
        for i, row in enumerate(t.rows)])


def table_csv_noticed(result: AnalysisResult, t: Table) -> str:
    """`table_csv`, preceded by the read-time notice when an earlier version computed the table wrongly (v1.7.1)."""
    from ...analysis.sem.stored_notices import table_text

    n = table_text(result, t)
    return (f"# {n}\n" if n else "") + table_csv(t)


class ResultTablesDialog(QDialog):
    """Sortable view of one result's tables. Sorting uses the stored value (numbers numerically, missing last); Copy
    (Ctrl+C) copies the selected cells - or the whole table when nothing is selected - as tab-separated stored
    values; Export writes the table as CSV."""

    out_of_date = staticmethod(lambda: "")      # v1.9.0: set by the page; the reason why this result no longer describes the data

    def _refused(self) -> bool:
        why = self.out_of_date()
        if why:
            self.status.setText(f"Not copied or exported: this result is out of date: {why}.")
        return bool(why)

    def __init__(self, result: AnalysisResult, parent: QWidget | None = None):
        super().__init__(parent)
        from ..models import FrameModel, NumericSortProxy

        self.result = result
        self.setWindowTitle(f"Tables — {result.title}")
        self.resize(900, 520)
        lay = QVBoxLayout(self)
        top = QHBoxLayout()
        top.addWidget(QLabel("Table:"))
        self.choice = QComboBox()
        for i, t in enumerate(result.tables):
            self.choice.addItem(t.name, i)
        top.addWidget(self.choice, 1)
        lay.addLayout(top)
        self.model = FrameModel(digits=4)
        self.proxy = NumericSortProxy(self)
        self.proxy.setSourceModel(self.model)
        self.view = QTableView()
        self.view.setModel(self.proxy)
        self.view.setSortingEnabled(True)
        self.view.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.view.horizontalHeader().setSortIndicatorShown(True)
        lay.addWidget(self.view, 1)
        self.notes = QLabel("")
        self.notes.setWordWrap(True)
        self.notes.setObjectName("hint")
        lay.addWidget(self.notes)
        self.status = QLabel("")
        lay.addWidget(self.status)
        btns = QDialogButtonBox(QDialogButtonBox.Close)
        copy = btns.addButton("Copy (Ctrl+C)", QDialogButtonBox.ActionRole)
        copy.clicked.connect(self.copy)
        export = btns.addButton("Export CSV…", QDialogButtonBox.ActionRole)
        export.clicked.connect(lambda: self.export())
        btns.rejected.connect(self.reject)
        lay.addWidget(btns)
        QShortcut(QKeySequence.Copy, self.view, activated=self.copy)
        self.choice.currentIndexChanged.connect(self._show)
        self._show()

    def table(self) -> Table | None:
        i = self.choice.currentData()
        return self.result.tables[i] if i is not None else None

    def _show(self, *_) -> None:
        t = self.table()
        self.view.sortByColumn(-1, Qt.AscendingOrder)       # a new table starts in its stored order
        self.model.set_frame(table_frame(t) if t else pd.DataFrame())
        from ...analysis.sem.stored_notices import table_text

        self.notes.setText(" ".join(x for x in (table_text(self.result, t), t.notes) if x) if t else
                           "This result has no tables.")

    def selected_text(self) -> str:
        """The selection (or the whole table) as tab-separated STORED values, in the current sort order."""
        idx = self.view.selectionModel().selectedIndexes() if self.view.selectionModel() else []
        frame = self.model.frame
        if idx:
            rows = sorted({i.row() for i in idx})
            cols = sorted({i.column() for i in idx})
        else:
            rows, cols = list(range(self.proxy.rowCount())), list(range(self.proxy.columnCount()))
        from ...export.safe_text import tsv_text

        out = [[str(frame.columns[c]) for c in cols]]
        for r in rows:
            src = self.proxy.mapToSource(self.proxy.index(r, 0)).row()
            out.append([self._raw(src, c) for c in cols])
        return tsv_text(out)                      # EXT-A3-02: one line per row, one column per cell

    def _raw(self, row: int, col: int):
        """The STORED cell (AUD9-08: never the pandas frame, which turns an int column with a gap into floats)."""
        t = self.table()
        off = 1 if t.row_names else 0
        if col < off:
            return t.row_names[row] if row < len(t.row_names) else ""
        return t.rows[row][col - off]

    def copy(self) -> None:
        from PySide6.QtWidgets import QApplication

        if self._refused():
            return
        text = self.selected_text()
        QApplication.clipboard().setText(text)
        self.status.setText(f"Copied {max(len(text.splitlines()) - 1, 0):,} row(s).")

    def export(self, path: str | None = None) -> None:
        from pathlib import Path

        from PySide6.QtWidgets import QFileDialog

        t = self.table()
        if t is None or self._refused():
            return
        if path is None:
            was_shown = self.window().isVisible()
            path, _ = QFileDialog.getSaveFileName(self, "Export table", f"{t.name[:40]}.csv", "CSV (*.csv)")
            if not path:
                return
            if was_shown and not self.window().isVisible():     # beta.2: withdrawn (project switch) inside the dialog
                self.status.setText("Not exported: this window was closed (another project was opened) while the "
                                    "save dialog was open.")
                return
        try:
            Path(path).write_text(table_csv_noticed(self.result, t), encoding="utf-8", newline="")
        except OSError as e:
            self.status.setText(f"Not exported: {e}")
            return
        self.status.setText(f"Exported {Path(path).name}.")
