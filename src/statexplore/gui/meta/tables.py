"""Shared table parts of the Meta-analysis page: study table, findings, rows to pick, result tables. All are model / view."""
from __future__ import annotations

from typing import Any

import pandas as pd
from PySide6.QtCore import QAbstractTableModel, QModelIndex, Qt, Signal
from PySide6.QtWidgets import QAbstractItemView, QHeaderView, QLabel, QTableView, QVBoxLayout, QWidget

from ...analysis.meta import check as CK
from ...analysis.meta import effects as FX
from ...core.schema import Table
from ..models import ResultFrameModel
from .wording import ROLE_TEXT, finding, reason, state_text

HEAD = {"ci_low": "CI low", "ci_high": "CI high", "yi": "effect (analysis scale)", "vi": "variance", "tau2": "tau²",
        "I2": "I² (%)", "pi_low": "prediction low", "pi_high": "prediction high", "off_center": "off center",
        "se_lowest": "lowest SE", "se_highest": "highest SE", "decimals_from": "decimals known from", "standard_error": "standard error", "weight_percent": "weight (%)", "row": "row", "p": "p", "low": "low", "high": "high"}


def setup_table(v: QTableView, name: str, *, multi: bool = False) -> QTableView:
    v.setAccessibleName(name)
    v.setSelectionBehavior(QAbstractItemView.SelectRows)
    v.setSelectionMode(QAbstractItemView.ExtendedSelection if multi else QAbstractItemView.SingleSelection)
    v.setEditTriggers(QAbstractItemView.NoEditTriggers)
    v.setTabKeyNavigation(False)                 # Tab leaves the table; the arrow keys move inside it
    v.setAlternatingRowColors(True)
    v.setWordWrap(False)
    v.verticalHeader().setVisible(False)
    v.verticalHeader().setDefaultSectionSize(24)
    v.horizontalHeader().setHighlightSections(False)
    v.horizontalHeader().setStretchLastSection(True)
    v.horizontalHeader().setResizeContentsPrecision(60)       # widths from the first rows, also for 10,000 rows
    return v


def fit_columns(v: QTableView, widest: int = 260) -> None:
    v.resizeColumnsToContents()
    h = v.horizontalHeader()
    for i in range(h.count()):
        if h.sectionSize(i) > widest:
            h.resizeSection(i, widest)


class NamedFrameModel(ResultFrameModel):
    """Result frame with readable column heads."""
    heads: dict[str, str] | None = {}         # None: the names of the data columns as they are

    def headerData(self, section: int, orientation: Qt.Orientation, role: int = Qt.DisplayRole) -> Any:  # noqa: N802
        out = super().headerData(section, orientation, role)
        if orientation == Qt.Horizontal and role == Qt.DisplayRole:
            return out if self.heads is None else self.heads.get(str(out), HEAD.get(str(out), out))
        return out


def study_frame(ck: CK.Check) -> pd.DataFrame:
    s = ck.synthesis
    raw = [r for r in s.required_roles() if r != "study"]
    data: dict[str, list[Any]] = {"row": [r.row for r in ck.rows], "study": [r.label for r in ck.rows],
                                  "state": [state_text(r) for r in ck.rows]}
    for role in raw:
        data[role] = [r.raw.get(role) for r in ck.rows]
    data["effect"] = [FX.display(r.yi, s.is_ratio) for r in ck.rows]
    data["se"] = [r.se if r.yi is not None else None for r in ck.rows]
    data["remark"] = [reason(r, s) or ("0.5 added to all cells" if r.corrected else "") for r in ck.rows]
    df = pd.DataFrame(data)
    df["state"], df["study"], df["remark"] = (df[c].astype(object) for c in ("state", "study", "remark"))
    return df


class StudyTable(QTableView):
    """All rows with their state. `show_states` filters, `set_query` searches study names and reasons."""

    def __init__(self, name: str = "Studies"):
        super().__init__()
        setup_table(self, name, multi=True)
        self.model_ = NamedFrameModel(pd.DataFrame())
        self.model_.setParent(self)
        self.names = {**{k: v for k, v in ROLE_TEXT.items() if k != "study"}, "effect": "Effect", "state": "State",
                             "study": "Study", "row": "Row", "remark": "Remark"}
        self.model_.heads = self.names
        self.setModel(self.model_)
        self.setSortingEnabled(True)
        self.sortByColumn(0, Qt.AscendingOrder)
        self.check: CK.Check | None = None
        self._shape: tuple[str, ...] = ()

    def set_check(self, ck: CK.Check | None) -> None:
        self.check, self.model_.heads = ck, self.names
        df = study_frame(ck) if ck is not None else pd.DataFrame()
        self.model_.set_frame(df, warning=[r.state == CK.HELD for r in ck.rows] if ck is not None else None)
        shape = tuple(map(str, df.columns))
        if shape != self._shape:                 # keep the person's column widths while only values change
            self._shape = shape
            fit_columns(self)

    def show_raw(self, ds: Any, n: int = 50) -> None:
        """The first rows of the data as they are, while the columns are not assigned yet."""
        self.check, self._shape, self.model_.heads = None, (), None
        self.model_.set_only_rows(None)
        self.model_.set_frame(ds.analysis_frame().head(n) if ds is not None else pd.DataFrame())
        fit_columns(self, 160)

    def show_states(self, states: tuple[str, ...] | None) -> None:
        self.model_.set_only_rows(None if states is None or self.check is None else
                                  [i for i, r in enumerate(self.check.rows) if r.state in states])

    def rows(self) -> tuple[int, ...]:
        """Imported row numbers of the selection."""
        if self.check is None or self.selectionModel() is None:
            return ()
        return tuple(sorted(self.check.rows[self.model_.source_row(i.row())].row
                            for i in self.selectionModel().selectedRows()))

    def go_to(self, row: int) -> bool:
        """Select and show one imported row; False when a filter hides it."""
        src = next((i for i, r in enumerate(self.check.rows) if r.row == row), -1) if self.check else -1
        at = self.model_.view_row(src) if src >= 0 else -1
        if at < 0:
            return False
        self.selectRow(at)
        self.scrollTo(self.model_.index(at, 0), QAbstractItemView.PositionAtCenter)
        return True


class RowPicker(QAbstractTableModel):
    """Rows with a tick box in the first column (Space ticks the current row)."""
    picked = Signal()

    def __init__(self, parent: Any = None, columns: tuple[str, ...] = ("Leave out", "Row", "Study")):
        super().__init__(parent)
        self.columns = columns
        self.items: list[tuple[int, list[str]]] = []          # (imported row, texts)
        self.on: set[int] = set()

    def set_items(self, items: list[tuple[int, list[str]]], columns: tuple[str, ...], on: Any = ()) -> None:
        self.beginResetModel()
        self.items, self.columns, self.on = items, columns, set(on)
        self.endResetModel()

    def set_on(self, rows: Any) -> None:
        self.on = set(rows) & {r for r, _t in self.items}
        if self.items:
            self.dataChanged.emit(self.index(0, 0), self.index(len(self.items) - 1, 0), [Qt.CheckStateRole, Qt.DisplayRole])
        self.picked.emit()

    def rowCount(self, parent: QModelIndex = QModelIndex()) -> int:  # noqa: N802
        return 0 if parent.isValid() else len(self.items)

    def columnCount(self, parent: QModelIndex = QModelIndex()) -> int:  # noqa: N802
        return 0 if parent.isValid() else len(self.columns)

    def headerData(self, section: int, orientation: Qt.Orientation, role: int = Qt.DisplayRole) -> Any:  # noqa: N802
        return self.columns[section] if role == Qt.DisplayRole and orientation == Qt.Horizontal else None

    def flags(self, index: QModelIndex) -> Any:
        f = Qt.ItemIsEnabled | Qt.ItemIsSelectable
        return f | Qt.ItemIsUserCheckable if index.column() == 0 else f

    def data(self, index: QModelIndex, role: int = Qt.DisplayRole) -> Any:
        if not index.isValid():
            return None
        row, texts = self.items[index.row()]
        if index.column() == 0:
            if role == Qt.CheckStateRole:
                return Qt.Checked if row in self.on else Qt.Unchecked
            if role == Qt.DisplayRole:
                return "Yes" if row in self.on else "No"
            if role == Qt.AccessibleTextRole:
                return f"{self.columns[0]}: {'yes' if row in self.on else 'no'}, {' '.join(texts)}"
            return None
        return texts[index.column() - 1] if role in (Qt.DisplayRole, Qt.ToolTipRole) else None

    def setData(self, index: QModelIndex, value: Any, role: int = Qt.EditRole) -> bool:  # noqa: N802
        if role != Qt.CheckStateRole or index.column() != 0:
            return False
        row = self.items[index.row()][0]
        (self.on.add if Qt.CheckState(value) == Qt.Checked else self.on.discard)(row)
        self.dataChanged.emit(index, index, [Qt.CheckStateRole, Qt.DisplayRole])
        self.picked.emit()
        return True


class PickerView(QTableView):
    """The view of a RowPicker: Space ticks the current row from any column."""

    def __init__(self, model: RowPicker, name: str):
        super().__init__()
        self.setModel(model)
        setup_table(self, name)
        self.setAccessibleDescription("The arrow keys move between rows. Space ticks or unticks the current row.")

    def keyPressEvent(self, e: Any) -> None:  # noqa: N802
        i = self.currentIndex()
        if e.key() == Qt.Key_Space and i.isValid():
            m, j = self.model(), i.siblingAtColumn(0)
            m.setData(j, Qt.Unchecked if m.data(j, Qt.CheckStateRole) == Qt.Checked else Qt.Checked, Qt.CheckStateRole)
            return
        super().keyPressEvent(e)


class FindingsModel(QAbstractTableModel):
    """The findings of a check: what kind, what, which rows."""
    COLUMNS = ("Kind", "Finding", "Rows")

    def __init__(self, parent: Any = None) -> None:
        super().__init__(parent)
        self.all: list[CK.Issue] = []
        self.shown: list[CK.Issue] = []
        self.syn: Any = None

    def set_issues(self, issues: list[CK.Issue], syn: Any, kind: str = "all", query: str = "") -> None:
        self.beginResetModel()
        self.all, self.syn = issues, syn
        q = query.strip().casefold()
        self.shown = [i for i in issues if (kind == "all" or i.level == kind) and (not q or q in finding(i, syn).casefold())]
        self.shown.sort(key=lambda i: i.level != "block")
        self.endResetModel()

    def rowCount(self, parent: QModelIndex = QModelIndex()) -> int:  # noqa: N802
        return 0 if parent.isValid() else len(self.shown)

    def columnCount(self, parent: QModelIndex = QModelIndex()) -> int:  # noqa: N802
        return 0 if parent.isValid() else len(self.COLUMNS)

    def headerData(self, section: int, orientation: Qt.Orientation, role: int = Qt.DisplayRole) -> Any:  # noqa: N802
        return self.COLUMNS[section] if role == Qt.DisplayRole and orientation == Qt.Horizontal else None

    def data(self, index: QModelIndex, role: int = Qt.DisplayRole) -> Any:
        if not index.isValid():
            return None
        i = self.shown[index.row()]
        if role == Qt.ToolTipRole:
            return finding(i, self.syn)
        if role != Qt.DisplayRole:
            return None
        if index.column() == 0:
            return "Needs a choice" if i.level == "block" else "Note"
        if index.column() == 1:
            return finding(i, self.syn, advice=False)
        return ", ".join(map(str, i.rows[:8])) + (f" and {len(i.rows) - 8} more" if len(i.rows) > 8 else "")


class ResultTable(QWidget):
    """One table of the result contract: title, sortable values, notes. `row_chosen` gives the imported row of a line."""
    row_chosen = Signal(int)

    def __init__(self, t: Table, max_rows: int = 12):
        super().__init__()
        self.table = t
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 6)
        head = QLabel(t.name)
        head.setObjectName("metaHead")
        lay.addWidget(head)
        self.view = setup_table(QTableView(), t.name)
        self.model_ = NamedFrameModel(pd.DataFrame(t.rows, columns=t.columns), p_columns=("p",))
        self.model_.setParent(self)
        self.model_.set_frame(self.model_.frame)
        self.view.setModel(self.model_)
        self.view.setSortingEnabled(len(t.rows) > 1)
        if len(t.rows) > 1:
            self.view.sortByColumn(-1, Qt.AscendingOrder)
        if "row" in t.columns:
            self.view.selectionModel().currentRowChanged.connect(self._chosen)
        head.setBuddy(self.view)
        fit_columns(self.view, 340)
        self.view.horizontalHeader().setStretchLastSection(False)
        self._rows = min(len(t.rows), max_rows)
        self._height()
        self.view.setVisible(bool(t.rows))
        self.view.horizontalHeader().setSectionResizeMode(QHeaderView.Interactive)
        lay.addWidget(self.view)
        self.notes = QLabel(t.notes or "")
        self.notes.setWordWrap(True)
        self.notes.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.notes.setVisible(bool(t.notes))
        lay.addWidget(self.notes)

    def _height(self) -> None:
        """All rows up to the limit, and room for the horizontal scroll bar only when the columns need it."""
        h = self.view.horizontalHeader()
        bar = self.view.horizontalScrollBar().sizeHint().height() if h.length() > self.width() - 24 else 0
        self.view.setFixedHeight(h.sizeHint().height() + 24 * self._rows + 4 + bar)

    def resizeEvent(self, e: Any) -> None:  # noqa: N802
        super().resizeEvent(e)
        self._height()

    def _chosen(self, now: QModelIndex, _old: QModelIndex) -> None:
        if now.isValid():
            self.row_chosen.emit(int(self.model_.frame["row"].iloc[self.model_.source_row(now.row())]))
