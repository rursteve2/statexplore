"""A11 display precision in the GUI: the Settings control, the exact (raw) view and copy of exact values.

Presentation only. The control changes `core.numfmt`'s policy (saved as a user preference); the exact view switches
display surfaces to the stored values' round-trip text. Nothing here changes a stored value, a result, a record, an
identity or an export; sorting keeps using the unrounded value (Qt.UserRole)."""
from __future__ import annotations

from dataclasses import replace
from typing import Any

from PySide6.QtCore import QEvent, QObject, Qt
from PySide6.QtWidgets import (
    QAbstractItemView, QApplication, QCheckBox, QComboBox, QDialog, QHBoxLayout, QLabel, QMenu, QSpinBox, QTextBrowser,
    QVBoxLayout, QWidget,
)

from ...core import numfmt
from .. import preferences
from .a11y import on_show
from .layout import fit_window

MODE_LABELS = (("adaptive", "Adaptive (recommended)"), ("significant", "Significant digits"),
               ("fixed", "Fixed decimals"))
EXACT_TEXT = "Show exact values"
COPY_EXACT = "Copy exact values"
COPY_TABLES_EXACT = "Copy tables with exact values"


class PrecisionSettings(QWidget):
    """Mode, significant digits, decimals and the export opt-in. Applied and saved on every change; an invalid
    combination is never applied (the spin box ranges keep it valid)."""

    def __init__(self, settings, parent: QWidget | None = None):
        super().__init__(parent)
        self.settings = settings
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        lay = QHBoxLayout()
        exp = QHBoxLayout()           # v1.6.0: the export choices on their own row (keeps the Settings page narrow)
        outer.addLayout(lay)
        outer.addLayout(exp)
        self.mode = QComboBox()
        for key, label in MODE_LABELS:
            self.mode.addItem(label, key)
        self.mode.setAccessibleName("Display precision mode")
        self.sig = QSpinBox()
        self.sig.setRange(1, 15)
        self.sig.setPrefix("significant digits ")
        self.decimals = QSpinBox()
        self.decimals.setRange(0, 15)
        self.decimals.setPrefix("decimals ")
        self.exports = QCheckBox("Use in Word / PDF / report exports")
        self.exports.setToolTip("Off (default): exported Word / PDF results and report text use the report precision "
                                f"profile ({numfmt.REPORT_PROFILE}: never p = 0, never rounded onto or across a "
                                "significance level). Exact exports (CSV, Excel, typed results, Copy tables) always "
                                "keep full precision.")
        self.legacy = QCheckBox("Legacy v1.4 numbers in exports (not recommended)")
        self.legacy.setToolTip("INT-160-01: the StatExplore 1.4 number format for Word / PDF / report exports, for "
                               "compatibility only. " + numfmt.LEGACY_WARNING + " Every such export carries this "
                               "warning.")
        self.legacy.setAccessibleName("Legacy v1.4 number format in exports")
        self.mode.setToolTip("How numbers are shown in results, reports and plots. Adaptive: at least 4 significant "
                             "digits (and at least 3 decimals), more where needed to keep estimates, interval ends, "
                             "thresholds and bounds (0, 1) apart. Display only: stored values, decisions and sorting "
                             "always use the full-precision values (View > Exact values shows them).")
        for w in (self.mode, self.sig, self.decimals):
            lay.addWidget(w)
        lay.addStretch()
        for w in (self.exports, self.legacy):
            exp.addWidget(w)
        exp.addStretch()
        self._load(numfmt.get_policy())
        self.mode.currentIndexChanged.connect(self._changed)
        self.sig.valueChanged.connect(self._changed)
        self.decimals.valueChanged.connect(self._changed)
        self.exports.toggled.connect(self._changed)
        self.legacy.toggled.connect(self._legacy_toggled)

    def confirm_legacy(self) -> bool:
        """The explicit acknowledgment of numfmt.LEGACY_WARNING (tests replace this method)."""
        from PySide6.QtWidgets import QMessageBox

        return QMessageBox.warning(self, "Legacy export numbers", numfmt.LEGACY_WARNING + "\n\nUse the legacy format "
                                   "anyway?", QMessageBox.Yes | QMessageBox.No, QMessageBox.No) == QMessageBox.Yes

    def _legacy_toggled(self, on: bool) -> None:
        if on and not self.confirm_legacy():
            self.legacy.blockSignals(True)
            self.legacy.setChecked(False)
            self.legacy.blockSignals(False)
            return
        numfmt.set_export_legacy(on, acknowledged=on)
        if self.settings is not None:
            preferences.save_export_legacy(self.settings, on)
        self._sync_enabled()

    def _load(self, pol: numfmt.Policy) -> None:
        for w in (self.mode, self.sig, self.decimals, self.exports):
            w.blockSignals(True)
        self.mode.setCurrentIndex(max(0, self.mode.findData(pol.mode)))
        self.sig.setValue(pol.sig)
        self.decimals.setValue(pol.decimals)
        self.exports.setChecked(pol.apply_to_exports)
        self.legacy.blockSignals(True)
        self.legacy.setChecked(numfmt.export_legacy())
        self.legacy.blockSignals(False)
        for w in (self.mode, self.sig, self.decimals, self.exports):
            w.blockSignals(False)
        self._sync_enabled()

    def _sync_enabled(self) -> None:
        fixed = self.mode.currentData() == "fixed"
        self.decimals.setEnabled(fixed)
        self.sig.setEnabled(not fixed)
        self.exports.setEnabled(not self.legacy.isChecked())     # the legacy choice wins over the opt-in

    def policy(self) -> numfmt.Policy:
        sig = self.sig.value()
        return replace(numfmt.get_policy(), mode=self.mode.currentData(), sig=sig, max_sig=max(8, sig),
                       decimals=self.decimals.value(), apply_to_exports=self.exports.isChecked())

    def _changed(self, *_) -> None:
        self._sync_enabled()
        pol = self.policy()
        numfmt.set_policy(pol)
        if self.settings is not None:
            preferences.save_display_policy(self.settings, pol)


# ---- exact view and copy ------------------------------------------------------------------------------------------
def _source(model):
    while hasattr(model, "sourceModel") and model.sourceModel() is not None:
        model = model.sourceModel()
    return model


def _exact_cell(index) -> str:
    """The exact text of a cell: the stored value behind it (Qt.UserRole), not its display text."""
    v = index.data(Qt.UserRole)
    if v is None:
        v = index.data(Qt.DisplayRole)
        return "" if v is None else str(v)
    if isinstance(v, str):
        return v
    return numfmt.raw(v)


def selection_tsv(view: QAbstractItemView, exact: bool) -> str:
    """Selected cells (else the current cell) as TSV in view order; exact = stored values at full precision."""
    idx = view.selectionModel().selectedIndexes() if view.selectionModel() else []
    if not idx and view.currentIndex().isValid():
        idx = [view.currentIndex()]
    rows: dict[int, dict[int, str]] = {}
    for i in idx:
        txt = _exact_cell(i) if exact else (i.data(Qt.DisplayRole) or "")
        rows.setdefault(i.row(), {})[i.column()] = str(txt)
    cols = sorted({c for r in rows.values() for c in r})
    return "\n".join("\t".join(r.get(c, "") for c in cols) for _k, r in sorted(rows.items()))


def exact_actions(menu: QMenu) -> None:
    act = menu.addAction(EXACT_TEXT)
    act.setCheckable(True)
    act.setChecked(numfmt.exact_view())
    act.toggled.connect(numfmt.set_exact_view)


def _out_of_date(view: QWidget) -> bool:
    """v1.9.0: the page or window around the view says whether the result it shows is out of date; its copy commands are then off."""
    w = view
    while w is not None:
        if hasattr(w, "out_of_date"):
            return bool(w.out_of_date())
        w = w.parentWidget()
    return False


def table_menu(view: QAbstractItemView) -> QMenu:
    menu, current = QMenu(view), not _out_of_date(view)
    menu.addAction("Copy", lambda: QApplication.clipboard().setText(selection_tsv(view, False))).setEnabled(current)
    menu.addAction(COPY_EXACT, lambda: QApplication.clipboard().setText(selection_tsv(view, True))).setEnabled(current)
    menu.addSeparator()
    exact_actions(menu)
    return menu


def result_menu(view: QTextBrowser, result) -> QMenu:
    from ...analysis.interpret import tables_tsv

    menu = view.createStandardContextMenu()
    menu.addSeparator()
    menu.addAction(COPY_TABLES_EXACT, lambda: QApplication.clipboard().setText(tables_tsv(result))).setEnabled(not _out_of_date(view))
    exact_actions(menu)
    return menu


class ExactViewMenus(QObject):
    """Application event filter: adds the exact-value actions to the context menu of every result table (a view over a
    gui.models table model) and every result view rendered by gui.result_view.render, without changing any page. Views
    with their own context menu (a custom policy) are left alone."""

    def eventFilter(self, obj: QObject, event: QEvent) -> bool:  # noqa: N802 (Qt override)
        kind = event.type()
        if kind == QEvent.Show and isinstance(obj, QWidget):
            on_show(obj)                      # v1.8.0 44D: keyboard and screen-reader defaults
            if isinstance(obj, QDialog):
                fit_window(obj)               # v1.8.0 44C
            return False
        if kind != QEvent.ContextMenu:
            return False
        view = obj.parent() if isinstance(obj, QWidget) else None
        if view is None or view.contextMenuPolicy() != Qt.DefaultContextMenu:
            return False
        menu = self.menu_for(view)
        if menu is None:
            return False
        menu.exec(event.globalPos())
        menu.deleteLater()
        return True

    @staticmethod
    def menu_for(view: Any) -> QMenu | None:
        from ..models import DataPreviewModel, FrameModel
        from ..result_view import rendered_result

        if isinstance(view, QAbstractItemView) and view.model() is not None \
                and isinstance(_source(view.model()), (FrameModel, DataPreviewModel)):
            return table_menu(view)
        if isinstance(view, QTextBrowser):
            result = rendered_result(view)
            if result is not None:
                return result_menu(view, result)
        return None


def install(app: QApplication) -> ExactViewMenus:
    f = getattr(app, "_sx_exact_menus", None)
    if f is None:
        f = ExactViewMenus(app)
        app.installEventFilter(f)
        app._sx_exact_menus = f          # kept referenced
    return f
