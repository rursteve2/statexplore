"""Qt table models over pandas data (virtual: only visible cells are formatted)."""
from __future__ import annotations

import math
import weakref
from decimal import Decimal
from typing import Any

import numpy as np
import pandas as pd
from PySide6.QtCore import QAbstractTableModel, QModelIndex, QSortFilterProxyModel, Qt
from PySide6.QtGui import QColor, QFont

from ..core import numfmt
from ..core.dataset import Dataset
from ..core.schema import Table


# p-value column -> its natural-log twin (V134-002): sorting and tiny-value display use the log tail
LOG_P_TWIN = {"p": "log_p", "p_adj": "log_p_adj", "p_bh": "log_p_bh", "p_holm": "log_p_holm"}


def fmt_p(v: float, log_p: float | None = None) -> str:
    """p-value display (v1.3.1 §6.6, V134-002): never a literal 0 from underflow or rounding; below 1e-300 the exact
    log10 magnitude is shown when known; exports keep the full value and the log tail."""
    if log_p is not None and log_p == log_p and log_p / math.log(10) < -300:
        return "< 1e-300" + (f" (log10 p = {log_p / math.log(10):.2f})" if math.isfinite(log_p) else
                             " (magnitude not recorded)")
    if v <= 0:
        return "< 1e-300"
    return f"{v:.2e}" if v < 1e-4 else f"{v:.4f}"


def fmt(value: Any, digits: int = 3) -> str:
    if value is None:
        return ""
    if isinstance(value, float):
        if math.isnan(value):
            return ""
        if value.is_integer() and abs(value) < 1e15:
            return str(int(value))
        return f"{value:.{digits}f}"
    if value is pd.NA or value is pd.NaT:
        return ""
    return str(value)


# A11: every live table model re-renders its text (DisplayRole only: sort, filter and selection untouched) when the
# display policy or the exact view changes
_LIVE_MODELS: "weakref.WeakSet[QAbstractTableModel]" = weakref.WeakSet()


def _refresh_models() -> None:
    for m in list(_LIVE_MODELS):
        try:
            m.display_changed()
        except RuntimeError:          # the C++ model is gone
            _LIVE_MODELS.discard(m)


numfmt.subscribe(_refresh_models)

# the data grid shows the user's own values: 6 decimals as before, never a nonzero value as 0, no exponent for large
# numbers (A11; the stored data are untouched)
DATA_POLICY = numfmt.Policy(mode="fixed", decimals=6, sci_large=1e300)


def data_text(value: Any) -> str:
    if numfmt.show_exact() and isinstance(value, (int, float, np.integer, np.floating)) and not isinstance(value, bool):
        return numfmt.raw(value)
    if isinstance(value, float) and math.isfinite(value) and not value.is_integer():
        return numfmt.fmt_num(value, policy=DATA_POLICY)
    return fmt(value, 6)


def _font(bold: bool = False, italic: bool = False) -> QFont:
    f = QFont()
    if bold:
        f.setBold(True)
    if italic:
        f.setItalic(True)
    return f


class DataPreviewModel(QAbstractTableModel):
    """Spreadsheet-style view of the raw data; optional value-label display."""

    def __init__(self, ds: Dataset | None = None):
        super().__init__()
        _LIVE_MODELS.add(self)
        self.ds = ds
        self.show_labels = False
        self._cols: list[str] = []
        self._keep = None  # row filter mask; filtered-out rows are greyed
        self._reset_columns()

    def set_dataset(self, ds: Dataset | None) -> None:
        self.beginResetModel()
        self.ds = ds
        self._reset_columns()
        self.endResetModel()

    def set_show_labels(self, on: bool) -> None:
        self.beginResetModel()
        self.show_labels = on
        self.endResetModel()

    def refresh_headers(self) -> None:
        self.headerDataChanged.emit(Qt.Horizontal, 0, max(0, len(self._cols) - 1))

    def display_changed(self) -> None:
        if self.rowCount() and self.columnCount():
            self.dataChanged.emit(self.index(0, 0), self.index(self.rowCount() - 1, self.columnCount() - 1),
                                  [Qt.DisplayRole])

    def _reset_columns(self) -> None:
        self._cols = list(self.ds.variables) if self.ds else []
        self._keep = self.ds.row_mask().to_numpy() if self.ds is not None and self.ds.filters else None

    def refresh_all(self) -> None:
        self.beginResetModel()
        self._reset_columns()
        self.endResetModel()

    def rowCount(self, parent: QModelIndex = QModelIndex()) -> int:
        return 0 if parent.isValid() or self.ds is None else self.ds.n_rows

    def columnCount(self, parent: QModelIndex = QModelIndex()) -> int:
        return 0 if parent.isValid() else len(self._cols)

    def data(self, index: QModelIndex, role: int = Qt.DisplayRole) -> Any:
        if self.ds is None or not index.isValid():
            return None
        name = self._cols[index.column()]
        value = self.ds.column(name).iat[index.row()]
        if role == Qt.DisplayRole:
            if pd.isna(value):
                return ""
            v = self.ds.variables[name]
            if self.show_labels and value in v.value_labels:
                return v.value_labels[value]
            return data_text(plain(value) if isinstance(value, np.generic) else value)
        # a status is a color, a font and a text (tool tip, screen reader): never the color alone (v1.8.0 44D)
        if self._keep is not None and not self._keep[index.row()]:
            if role == Qt.ForegroundRole:
                return QColor("#6b6b6b")
            if role == Qt.FontRole:
                return _font(italic=True)
            if role in (Qt.ToolTipRole, Qt.AccessibleDescriptionRole):
                return "Row excluded by the active filters"
        if role in (Qt.ForegroundRole, Qt.FontRole, Qt.ToolTipRole, Qt.AccessibleDescriptionRole) and not pd.isna(value):
            v = self.ds.variables[name]
            if v.has_user_missing() and self.ds.is_user_missing_value(v, value):
                if role == Qt.ForegroundRole:
                    return QColor("#c62828")
                if role == Qt.FontRole:
                    return _font(bold=True)
                return "User-missing code (treated as missing in analyses)"
        return None

    def headerData(self, section: int, orientation: Qt.Orientation, role: int = Qt.DisplayRole) -> Any:
        if role == Qt.DisplayRole:
            if orientation == Qt.Horizontal and self.ds:
                return self.ds.variables[self._cols[section]].display_name
            if orientation == Qt.Vertical:
                return str(section + 1)
        if role == Qt.ToolTipRole and orientation == Qt.Horizontal and self.ds:
            v = self.ds.variables[self._cols[section]]
            return f"{v.name}\n{v.label}" if v.label else v.name
        return None


def sort_value(value: Any) -> float | str | None:
    """A comparable sort key: finite numbers as float (numpy, nullable pandas, Decimal and numeric
    strings included), other text as text, and None for anything missing or non-finite."""
    if value is None or value is pd.NA or value is pd.NaT:
        return None
    if isinstance(value, (bool, np.bool_)):
        return float(value)
    if isinstance(value, (int, float, np.integer, np.floating, Decimal)):
        f = float(value)
        return f if math.isfinite(f) else None
    text = str(value).strip()
    if not text:
        return None
    try:
        f = float(text)
    except ValueError:
        return text
    return f if math.isfinite(f) else None


def plain(value: Any) -> Any:
    """numpy / pandas scalars as plain Python values (Qt-safe); missing as None."""
    if value is None or value is pd.NA or value is pd.NaT:
        return None
    if isinstance(value, np.generic):
        value = value.item()
    if isinstance(value, Decimal):
        value = float(value)
    if isinstance(value, float) and not math.isfinite(value):
        return None
    return value


class NumericSortProxy(QSortFilterProxyModel):
    """Sorts by the raw value in Qt.UserRole: numbers numerically, text case-insensitively,
    numbers before text, and missing / NaN / infinite values LAST in both directions.
    Optionally shows only the source rows in `only_rows`."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setSortRole(Qt.UserRole)
        self.setFilterKeyColumn(-1)
        self.setFilterCaseSensitivity(Qt.CaseInsensitive)
        self.only_rows: set[int] | None = None

    def set_only_rows(self, rows: set[int] | None) -> None:
        self.beginFilterChange()
        self.only_rows = rows
        self.endFilterChange(QSortFilterProxyModel.Direction.Rows)

    def filterAcceptsRow(self, row: int, parent: QModelIndex) -> bool:  # noqa: N802 (Qt override)
        if self.only_rows is not None and row not in self.only_rows:
            return False
        return super().filterAcceptsRow(row, parent)

    def lessThan(self, left: QModelIndex, right: QModelIndex) -> bool:  # noqa: N802 (Qt override)
        a = sort_value(left.data(self.sortRole()))
        b = sort_value(right.data(self.sortRole()))
        if a is None or b is None:
            if a is None and b is None:
                return False
            # Qt sorts descending by reversing lessThan; flip so missing stays at the bottom
            return (a is None) == (self.sortOrder() == Qt.DescendingOrder)
        if isinstance(a, float) != isinstance(b, float):
            return isinstance(a, float)              # numbers before text
        if isinstance(a, str):
            return a.casefold() < b.casefold()
        return a < b


HIGHLIGHT_BG = QColor(56, 142, 60, 46)    # subdued, translucent: readable in light and dark themes
WARNING_BG = QColor(245, 166, 35, 40)


class FrameModel(QAbstractTableModel):
    """Read-only, sortable view of a DataFrame (summaries, result tables). Sorting uses the raw
    value (Qt.UserRole); formatting never changes the sort key. Optional per-row status:
    `highlight` / `warning` masks give a subdued background and a tooltip."""

    def __init__(self, frame: pd.DataFrame | None = None, digits: int = 3, p_columns: tuple[str, ...] = ()):
        super().__init__()
        _LIVE_MODELS.add(self)
        self.frame = frame if frame is not None else pd.DataFrame()
        self.digits = digits          # v1.4 fixed decimals; A11: display text now follows the display policy
        self._fmt_cache: dict[str, tuple[str, int]] = {}
        self.p_columns = set(p_columns)
        self.log_twins: dict[str, np.ndarray] = {}    # p column -> natural-log p of each row (set by the owner)
        self.highlight: np.ndarray | None = None
        self.warning: np.ndarray | None = None
        self.row_tips: list[str] | None = None
        self.status_col: str | None = None       # column whose text comes from the row status
        self.status_text: list[str] | None = None

    # ---- A11 display text --------------------------------------------------------------------------------------
    EXPAND_MAX_ROWS = 5000      # columns up to this length get the common adaptive expansion of numfmt.fmt_many

    def display_changed(self) -> None:
        self._fmt_cache.clear()
        if self.rowCount() and self.columnCount():
            self.dataChanged.emit(self.index(0, 0), self.index(self.rowCount() - 1, self.columnCount() - 1),
                                  [Qt.DisplayRole])

    def _column_format(self, name: str) -> tuple[str, int]:
        """(kind, expansion step) of a column under the current policy (cached until the frame or policy changes)."""
        key = str(name)
        if key not in self._fmt_cache:
            kind = numfmt.kind_of_column(key)
            extra = 0
            if kind != "p" and len(self.frame) <= self.EXPAND_MAX_ROWS:
                col = self.frame[name] if name in self.frame.columns else None
                if col is not None and not isinstance(col, pd.DataFrame):
                    vals = [plain(v) for v in col.tolist()]
                    vals = [v for v in vals if isinstance(v, (int, float)) and not isinstance(v, bool)]
                    extra = numfmt.expansion(vals, kind=kind) if vals else 0
            self._fmt_cache[key] = (kind, extra)
        return self._fmt_cache[key]

    def display_text(self, name: str, value: Any, original: Any = None, log_p: float | None = None,
                     p_col: bool = False) -> str:
        """The cell text: '' for missing (None / NaN), exact repr in the exact view, else the display policy."""
        o = original.item() if isinstance(original, np.generic) else original
        if isinstance(o, float) and math.isinf(o):
            return numfmt.raw(o) if numfmt.show_exact() else numfmt.fmt_num(o)
        if not isinstance(value, (int, float)) or isinstance(value, bool):
            return fmt(value, self.digits)
        if numfmt.show_exact():
            return numfmt.raw(value)
        if p_col:
            return numfmt.fmt_p(value, log10_p=None if log_p is None else log_p / math.log(10))
        kind, extra = self._column_format(name)
        return numfmt.fmt_num(value, kind=kind, unit="", extra=extra)

    def set_frame(self, frame: pd.DataFrame, highlight=None, warning=None, tips: list[str] | None = None) -> None:
        self._fmt_cache.clear()
        self.beginResetModel()
        self.frame = frame.reset_index(drop=True)
        self.highlight = None if highlight is None else np.asarray(highlight, bool)
        self.warning = None if warning is None else np.asarray(warning, bool)
        self.row_tips = tips
        self.endResetModel()

    def set_row_status(self, highlight=None, warning=None, tips: list[str] | None = None,
                       text: list[str] | None = None) -> None:
        """Change only the row styling (no reset: sort, filter and selection are untouched)."""
        self.highlight = None if highlight is None else np.asarray(highlight, bool)
        self.warning = None if warning is None else np.asarray(warning, bool)
        self.row_tips = tips
        self.status_text = text
        if len(self.frame):
            self.dataChanged.emit(self.index(0, 0), self.index(len(self.frame) - 1, self.frame.shape[1] - 1),
                                  [Qt.BackgroundRole, Qt.ToolTipRole, Qt.DisplayRole])

    def rowCount(self, parent: QModelIndex = QModelIndex()) -> int:
        return 0 if parent.isValid() else len(self.frame)

    def columnCount(self, parent: QModelIndex = QModelIndex()) -> int:
        return 0 if parent.isValid() else self.frame.shape[1]

    def data(self, index: QModelIndex, role: int = Qt.DisplayRole) -> Any:
        if not index.isValid():
            return None
        r = index.row()
        if role == Qt.BackgroundRole:
            if self.highlight is not None and r < len(self.highlight) and self.highlight[r]:
                return HIGHLIGHT_BG
            if self.warning is not None and r < len(self.warning) and self.warning[r]:
                return WARNING_BG
            return None
        if role in (Qt.ToolTipRole, Qt.AccessibleDescriptionRole) and self.row_tips is not None and r < len(self.row_tips) and self.row_tips[r]:
            return self.row_tips[r]
        if role == Qt.AccessibleDescriptionRole:      # the shading of the row, for a screen reader (44D)
            shade = self.data(index, Qt.BackgroundRole)
            return None if shade is None else "Highlighted row" if shade is HIGHLIGHT_BG else "Row with a warning"
        if self.status_text is not None and self.frame.columns[index.column()] == self.status_col:
            if role in (Qt.DisplayRole, Qt.UserRole):
                return self.status_text[r] if r < len(self.status_text) else ""
            return None
        original = self.frame.iat[r, index.column()]
        value = plain(original)
        if role == Qt.DisplayRole:
            name = self.frame.columns[index.column()]
            if name in self.p_columns and isinstance(value, (int, float)) \
                    and not isinstance(value, bool) and value == value:
                tw = self.log_twins.get(name)
                lp = float(tw[r]) if tw is not None and r < len(tw) else None
                return self.display_text(name, value, original, lp, p_col=True)
            return self.display_text(name, value, original)
        if role == Qt.ToolTipRole:   # full text of long cells (formulas, labels) that the column may truncate
            return value if isinstance(value, str) and len(value) > 24 else None
        if role == Qt.UserRole:  # raw (unrounded) value for sorting
            return value
        if role == Qt.TextAlignmentRole and isinstance(value, (int, float)) and not isinstance(value, bool):
            return int(Qt.AlignRight | Qt.AlignVCenter)
        return None

    header_tips: dict[str, str] = {}     # column name -> definition shown as the header tooltip (P2-06)

    def headerData(self, section: int, orientation: Qt.Orientation, role: int = Qt.DisplayRole) -> Any:
        if role == Qt.ToolTipRole and orientation == Qt.Horizontal:
            return self.header_tips.get(str(self.frame.columns[section]))
        if role != Qt.DisplayRole:
            return None
        if orientation == Qt.Horizontal:
            return str(self.frame.columns[section])
        return str(section + 1)


class ResultFrameModel(FrameModel):
    """FrameModel with vectorised sorting and searching for very large result tables (hundreds of
    thousands of rows): no per-row Python callbacks. Same sort rules as NumericSortProxy — numbers
    numerically, text case-insensitively, numbers before text, missing / NaN / infinite LAST in both
    directions, stable for ties. `lazy` columns are computed only for rows that are displayed."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._order = np.arange(0)
        self._sort_col, self._sort_order = -1, Qt.AscendingOrder
        self._query = ""
        self._hay: pd.Series | None = None
        self.only_rows: np.ndarray | None = None
        self.lazy: dict[str, Any] = {}
        self._lazy_cache: dict[tuple[int, str], Any] = {}

    # ---- data -------------------------------------------------------------------------
    def set_frame(self, frame: pd.DataFrame, highlight=None, warning=None, tips=None, lazy=None) -> None:
        self._fmt_cache.clear()
        self.beginResetModel()
        self.frame = frame.reset_index(drop=True)
        self.highlight = None if highlight is None else np.asarray(highlight, bool)
        self.warning = None if warning is None else np.asarray(warning, bool)
        self.row_tips = tips
        self.lazy = dict(lazy or {})
        self._lazy_cache.clear()
        self._hay = None
        self._order = self._compute_order()
        self.endResetModel()

    def set_row_status(self, highlight=None, warning=None, tips=None, text=None) -> None:
        self.highlight = None if highlight is None else np.asarray(highlight, bool)
        self.warning = None if warning is None else np.asarray(warning, bool)
        self.row_tips = tips
        self.status_text = text
        if self.rowCount():
            self.dataChanged.emit(self.index(0, 0), self.index(self.rowCount() - 1, self.frame.shape[1] - 1),
                                  [Qt.BackgroundRole, Qt.ToolTipRole, Qt.DisplayRole])

    def rowCount(self, parent: QModelIndex = QModelIndex()) -> int:  # noqa: N802
        return 0 if parent.isValid() else len(self._order)

    def source_row(self, row: int) -> int:
        return int(self._order[row])

    def view_row(self, source: int) -> int:
        hits = np.flatnonzero(self._order == source)
        return int(hits[0]) if len(hits) else -1

    def data(self, index: QModelIndex, role: int = Qt.DisplayRole) -> Any:
        if not index.isValid() or index.row() >= len(self._order):
            return None
        src = int(self._order[index.row()])
        name = self.frame.columns[index.column()]
        if name in self.lazy and role in (Qt.DisplayRole, Qt.UserRole, Qt.ToolTipRole):
            key = (src, name)
            if key not in self._lazy_cache:
                self._lazy_cache[key] = self.lazy[name](src)
            return self._lazy_cache[key]
        return super().data(self.createIndex(src, index.column()), role)

    # ---- sorting / searching -----------------------------------------------------------
    def sortColumn(self) -> int:  # noqa: N802 (Qt-style API, mirrors QSortFilterProxyModel)
        return self._sort_col

    def sortOrder(self):  # noqa: N802
        return self._sort_order

    def sort(self, column: int, order=Qt.AscendingOrder) -> None:
        self._sort_col, self._sort_order = column, order
        self.layoutAboutToBeChanged.emit()
        self._order = self._compute_order()
        self.layoutChanged.emit()

    def set_query(self, text: str) -> None:
        self._query = text.strip().casefold()
        self.beginResetModel()
        self._order = self._compute_order()
        self.endResetModel()

    def set_only_rows(self, rows) -> None:
        self.only_rows = None if rows is None else np.asarray(sorted(rows), dtype=int)
        self.beginResetModel()
        self._order = self._compute_order()
        self.endResetModel()

    def _sort_keys(self, column: int) -> list[np.ndarray]:
        name = self.frame.columns[column]
        if self.status_text is not None and name == self.status_col:
            col = pd.Series(self.status_text, dtype=object)
        else:
            col = self.frame.iloc[:, column]
            tw = self.log_twins.get(name) if name in self.p_columns else None
            if tw is not None and len(tw) == len(col):      # V134-002: order p-values by their log tail
                lp = pd.Series(tw, index=col.index, dtype=float)
                col = lp.where(~np.isneginf(lp), -1e308).where(lp.notna(), pd.to_numeric(col, errors="coerce"))
        num = pd.to_numeric(col, errors="coerce").astype(float)
        if "log10 p" in str(name) or str(name).startswith("log_p"):     # AUD134-02: -inf = smallest, not missing
            num = num.where(~np.isneginf(num.to_numpy()), -1e308)
        finite = np.isfinite(num.to_numpy())
        if col.dtype == object or pd.api.types.is_string_dtype(col):
            text = col.astype(str).str.strip()
            is_text = ~finite & col.notna().to_numpy() & (text != "").to_numpy() & (text.str.casefold() != "nan").to_numpy()
        else:
            text = pd.Series("", index=col.index)
            is_text = np.zeros(len(col), bool)
        missing = ~finite & ~is_text
        return [missing, is_text, np.where(finite, num.to_numpy(), 0.0), text.str.casefold().to_numpy()]

    def _compute_order(self) -> np.ndarray:
        n = len(self.frame)
        keep = np.ones(n, bool)
        if self.only_rows is not None:
            keep[:] = False
            keep[self.only_rows[self.only_rows < n]] = True
        if self._query:
            if self._hay is None:
                txt = [c for c in self.frame.columns if self.frame[c].dtype == object
                       or pd.api.types.is_string_dtype(self.frame[c])]
                hay = pd.Series("", index=self.frame.index, dtype=object)
                for c in txt:                                   # vectorised concatenation (no per-row Python)
                    hay = hay + " " + self.frame[c].astype(str)
                self._hay = hay.str.casefold()
            keep &= self._hay.str.contains(self._query, regex=False).to_numpy()
        if 0 <= self._sort_col < self.frame.shape[1] and n:
            missing, is_text, num, text = self._sort_keys(self._sort_col)
            asc = self._sort_order == Qt.AscendingOrder
            keys = pd.DataFrame({"m": missing, "t": is_text, "v": num, "s": text})
            order = keys.sort_values(["m", "t", "v", "s"], ascending=[True, asc, asc, asc], kind="stable").index.to_numpy()
            if not asc:   # descending: numbers (not text) come first, as in ascending
                key2 = keys.loc[order]
                order = key2.sort_values(["m", "t"], ascending=[True, True], kind="stable").index.to_numpy()
        else:
            order = np.arange(n)
        return order[keep[order]]


def table_to_frame(t: Table) -> pd.DataFrame:
    df = pd.DataFrame(t.rows, columns=t.columns)
    if t.row_names:
        df.insert(0, "variable", t.row_names)
    return df
