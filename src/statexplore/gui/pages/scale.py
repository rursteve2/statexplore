"""v1.6.0 D02: scale scoring workspace (Score definition): declare a versioned scale definition, preview the
row-level audit, confirm, and store the scores as D01 derived variables.

Since INT-160-02 (workstream infra2) the "Score definition" tab of the registered Scale Development workspace
(``ScaleWorkspace``, GUI_PAGES in extensions/ws_infra.py); the Dataset Explorer keeps a "Scale scoring" tab that is
only a shortcut to it (``ScaleShortcut``), so there is one editor and one preview per project."""
from __future__ import annotations

from typing import Any

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDoubleSpinBox, QFormLayout, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem,
    QMessageBox, QPushButton, QSpinBox, QSplitter, QTableWidget, QTableWidgetItem, QTabWidget, QVBoxLayout, QWidget,
)

from ...core import numfmt, scoring
from ...core.dataset import DatasetError
from ...core.derive import DeriveRefused
from ...core.variables import Storage

WORKSPACE_TITLE = "Scale Development"
ITEM_COLS = ["Item", "Min", "Max", "Reverse", "Weight", "Structural codes", "Category map (id=score; …)"]


class ScalePage(QWidget):
    def __init__(self, state: Any, parent: QWidget | None = None):
        super().__init__(parent)
        self.state = state
        self._preview: tuple[Any, Any, Any] | None = None      # (context, definition, results by subscale)
        lay = QVBoxLayout(self)
        intro = QLabel("Declare the scale: items, valid ranges or category maps, reversed items (declared, never "
                       "inferred), optional weights for every item, the scoring rule and the minimum answered. "
                       "Preview the row-level audit, then confirm: the definition is stored as a new version and "
                       "the scores become derived variables with lineage. Nothing is imputed or deleted.")
        intro.setWordWrap(True)
        lay.addWidget(intro)
        split = QSplitter(Qt.Horizontal)
        left = QWidget()
        ll = QVBoxLayout(left)
        form = QFormLayout()
        self.name_edit = QLineEdit()
        form.addRow("Scale name", self.name_edit)
        self.rule = QComboBox()
        self.rule.addItem("Complete cases (all applicable items answered)", "complete")
        self.rule.addItem("Minimum answered", "min_answered")
        self.min_kind = QComboBox()
        self.min_kind.addItem("count", "count")
        self.min_kind.addItem("proportion", "proportion")
        self.min_count = QSpinBox()
        self.min_count.setRange(1, 999)
        self.min_prop = QDoubleSpinBox()
        self.min_prop.setRange(0.01, 1.0)
        self.min_prop.setSingleStep(0.05)
        self.min_prop.setValue(0.5)
        self.min_kind.setAccessibleName("Minimum answered: counted as")
        self.min_count.setAccessibleName("Minimum answered: number of items")
        self.min_prop.setAccessibleName("Minimum answered: proportion of items")
        self.aggregate = QComboBox()
        for k, t in (("sum", "Sum"), ("mean", "Mean of answered items"), ("prorated_sum", "Prorated sum")):
            self.aggregate.addItem(t, k)
        self.structural = QComboBox()
        self.structural.addItem("Structural (not applicable) counts as missing", "count_as_missing")
        self.structural.addItem("Leave structural items out of the denominator", "exclude_from_denominator")
        self.subscales = QLineEdit()
        self.subscales.setPlaceholderText("optional: A: q01, q02, q03; B: q04, q05")
        mrow = QHBoxLayout()
        for w in (self.min_kind, self.min_count, self.min_prop):
            mrow.addWidget(w)
        form.addRow("Rule", self.rule)
        form.addRow("Minimum answered", mrow)
        form.addRow("Score", self.aggregate)
        form.addRow("Structural items", self.structural)
        form.addRow("Subscales", self.subscales)
        ll.addLayout(form)
        ll.addWidget(QLabel("Items (tick to include):"))
        self.item_list = QListWidget()
        self.item_list.itemChanged.connect(self._sync_items)
        ll.addWidget(self.item_list, 1)
        self.items = QTableWidget(0, len(ITEM_COLS))
        self.items.setHorizontalHeaderLabels(ITEM_COLS)
        self.item_list.setAccessibleName("Items to include")
        self.items.setAccessibleName("Settings of the included items")
        ll.addWidget(self.items, 2)
        btns = QHBoxLayout()
        self.preview_btn = QPushButton("Preview audit")
        self.preview_btn.clicked.connect(self.preview)
        self.confirm_btn = QPushButton("Confirm and create scores")
        self.confirm_btn.setEnabled(False)
        self.confirm_btn.clicked.connect(self.confirm)
        btns.addWidget(self.preview_btn)
        btns.addWidget(self.confirm_btn)
        btns.addStretch()
        ll.addLayout(btns)
        right = QWidget()
        rl = QVBoxLayout(right)
        self.message = QLabel()
        self.message.setWordWrap(True)
        self.message.setTextInteractionFlags(Qt.TextSelectableByMouse)
        rl.addWidget(self.message)
        self.audit = QTableWidget(0, 0)
        self.audit.setAccessibleName("Scoring audit")
        self.audit.setEditTriggers(QTableWidget.NoEditTriggers)
        rl.addWidget(self.audit, 1)
        self.versions = QLabel()
        self.versions.setWordWrap(True)
        rl.addWidget(self.versions)
        split.addWidget(left)
        split.addWidget(right)
        lay.addWidget(split, 1)
        for sig in (self.rule.currentIndexChanged, self.min_kind.currentIndexChanged):
            sig.connect(self._sync_rule)
        self._sync_rule()
        state.project_changed.connect(self.refresh)
        state.metadata_changed.connect(self.refresh)
        self.refresh()

    # ---- state ----
    def refresh(self) -> None:
        ds = self.state.dataset
        self._preview = None
        self.confirm_btn.setEnabled(False)
        checked = set(self._checked())
        self.item_list.blockSignals(True)
        self.item_list.clear()
        if ds is not None:
            for v in ds.variables.values():
                if ds.is_derived(v.name) or v.storage not in (Storage.NUMERIC, Storage.STRING):
                    continue
                it = QListWidgetItem(v.display_name)
                it.setData(Qt.UserRole, v.name)
                it.setFlags(it.flags() | Qt.ItemIsUserCheckable)
                it.setCheckState(Qt.Checked if v.name in checked else Qt.Unchecked)
                self.item_list.addItem(it)
        self.item_list.blockSignals(False)
        self._sync_items()
        self.versions.setText("" if ds is None else "Stored definitions: " + ("; ".join(
            f"{k} v{d.version} ({d.aggregate}, {d.rule})" for k, vs in ds.scales.items() for d in vs) or "none"))

    def _checked(self) -> list[str]:
        return [self.item_list.item(i).data(Qt.UserRole) for i in range(self.item_list.count())
                if self.item_list.item(i).checkState() == Qt.Checked]

    def _sync_rule(self) -> None:
        on = self.rule.currentData() == "min_answered"
        self.min_kind.setEnabled(on)
        self.min_count.setEnabled(on and self.min_kind.currentData() == "count")
        self.min_prop.setEnabled(on and self.min_kind.currentData() == "proportion")

    def _sync_items(self, *_a: Any) -> None:
        ds = self.state.dataset
        old = {self.items.item(r, 0).data(Qt.UserRole): [self.items.item(r, c).text() if self.items.item(r, c) else ""
                                                         for c in range(len(ITEM_COLS))]
               for r in range(self.items.rowCount()) if self.items.item(r, 0)}
        names = self._checked()
        self.items.setRowCount(len(names))
        for r, n in enumerate(names):
            text = ds is not None and ds.var(n).storage is Storage.STRING
            vals = old.get(n) or [ds.var(n).display_name, "" if text else "1", "" if text else "5", "", "", "", ""]
            for c, v in enumerate(vals):
                it = QTableWidgetItem(v)
                if c == 0:
                    it.setData(Qt.UserRole, n)
                    it.setFlags(it.flags() & ~Qt.ItemIsEditable)
                if c == 3:
                    it.setFlags((it.flags() | Qt.ItemIsUserCheckable) & ~Qt.ItemIsEditable)
                    it.setText("")
                    prev = self.items.item(r, 3)
                    it.setCheckState(Qt.Checked if n in old and prev is not None and prev.checkState() == Qt.Checked
                                     else Qt.Unchecked)
                self.items.setItem(r, c, it)
        self._preview = None
        self.confirm_btn.setEnabled(False)

    # ---- definition ----
    def definition(self) -> scoring.ScaleDefinition:
        def cell(r: int, c: int) -> str:
            it = self.items.item(r, c)
            return it.text().strip() if it else ""

        names = [self.items.item(r, 0).data(Qt.UserRole) for r in range(self.items.rowCount())]
        d: dict[str, Any] = {"items": names, "reverse": [], "rule": self.rule.currentData(),
                             "aggregate": self.aggregate.currentData(), "structural_rule": self.structural.currentData(),
                             "structural_codes": {}, "ranges": {}, "ordinal_map": {}}
        weights: dict[str, float] = {}
        for r, n in enumerate(names):
            try:
                if cell(r, 6):
                    d["ordinal_map"][n] = {k.strip(): float(v) for k, v in
                                           (p.rsplit("=", 1) for p in cell(r, 6).split(";") if p.strip())}
                else:
                    d["ranges"][n] = [float(cell(r, 1)), float(cell(r, 2))]
                if cell(r, 5):
                    d["structural_codes"][n] = [float(x) for x in cell(r, 5).replace(";", ",").split(",") if x.strip()]
                if cell(r, 4):
                    weights[n] = float(cell(r, 4))
            except ValueError:
                raise DeriveRefused("d02.score.invalid_definition", f"row {r + 1} ({n}): numbers expected") from None
            if self.items.item(r, 3).checkState() == Qt.Checked:
                d["reverse"].append(n)
        if weights:
            d["weights"] = weights
        if d["rule"] == "min_answered":
            d["min_answered"] = ({"count": self.min_count.value()} if self.min_kind.currentData() == "count"
                                 else {"proportion": round(self.min_prop.value(), 6)})
        subs: dict[str, list[str]] = {}
        for part in self.subscales.text().split(";"):
            if ":" in part:
                k, v = part.split(":", 1)
                by_display = {self.state.dataset.var(n).display_name: n for n in names}
                subs[k.strip()] = [by_display.get(x.strip(), x.strip()) for x in v.split(",") if x.strip()]
        return scoring.ScaleDefinition.from_simple(self.name_edit.text().strip(), d, subscales=subs)

    def preview(self) -> None:
        ds = self.state.dataset
        if ds is None:
            return
        try:
            defn = self.definition()
            scoring.validate_for_dataset(ds, defn)
            results = {sub: scoring.score(defn, ds.analysis_column, sub) for sub in [None, *defn.subscales]}
        except (DeriveRefused, DatasetError) as e:
            self.message.setText(f"Refused: {e}")
            self.confirm_btn.setEnabled(False)
            return
        self._preview = (self.state.context(), defn, results)
        total = results[None]
        lines = [f"<b>{defn.name}</b>: {int(total.scores.notna().sum())} of {len(total.scores)} respondents scored "
                 f"({defn.aggregate}, {defn.rule}" + (f", minimum {defn.min_answered}" if defn.min_answered else "") + ")."]
        for sub, res in results.items():
            if sub is not None:
                lines.append(f"Subscale {sub}: {int(res.scores.notna().sum())} scored.")
        for f in total.flags:
            lines.append(f"Flag: {f.get('detail', '')} [{f['id']}]")
        self.message.setText("<br>".join(lines))
        a = total.audit
        self.audit.setColumnCount(len(a.columns))
        self.audit.setHorizontalHeaderLabels(list(a.columns))
        self.audit.setRowCount(min(len(a), 500))
        for r in range(min(len(a), 500)):
            for c, col in enumerate(a.columns):
                v = a.iat[r, c]
                self.audit.setItem(r, c, QTableWidgetItem(numfmt.fmt_num(v) if col == "score" else str(v)))
        self.confirm_btn.setEnabled(True)

    def confirm(self) -> None:
        ds = self.state.dataset
        if ds is None or self._preview is None:
            return
        ctx, defn, _results = self._preview
        if not self.state.is_current(ctx):
            QMessageBox.information(self, "Scale scoring", "The project changed since the preview; nothing was created.")
            self.refresh()
            return
        from dataclasses import replace

        try:
            nxt = max((d.version for d in ds.scales.get(defn.name, [])), default=0) + 1
            outs = [f"{defn.name}_v{nxt}" + (f"_{sub}" if sub else "") for sub in [None, *defn.subscales]]
            for out in outs:                 # every output name is checked before anything is stored
                ds.check_new_name(out)
            stored = scoring.register_definition(ds, replace(defn, confirmed_by_user=True))
            if stored.version != nxt:        # an identical stored version exists: score it under its own number
                outs = [f"{stored.name}_v{stored.version}" + (f"_{sub}" if sub else "")
                        for sub in [None, *stored.subscales]]
                for out in outs:
                    ds.check_new_name(out)
            made = []
            for sub, out in zip([None, *stored.subscales], outs):
                scoring.score_to_variable(ds, stored, out, subscale=sub, confirmed=True)
                made.append(out)
        except (DeriveRefused, DatasetError) as e:
            self.message.setText(f"Refused: {e}")
            return
        self.state.notify_metadata_changed()
        self.message.setText(f"Created {', '.join(made)} from {stored.name} v{stored.version}.")


class ScaleWorkspace(QWidget):
    """The Scale Development workspace (v1.6.0 D02; sidebar section registered through GUI_PAGES). Tabs: "Score
    definition" (ScalePage, D02) and "Development assistant" (ScaleDevelopmentPage, R10 Scale Development Assistant)."""

    def __init__(self, state: Any, parent: QWidget | None = None):
        super().__init__(parent)
        self.state = state
        lay = QVBoxLayout(self)
        title = QLabel(WORKSPACE_TITLE)
        title.setObjectName("pageTitle")
        lay.addWidget(title)
        self.tabs = QTabWidget()
        from .scale_dev import ScaleDevelopmentPage

        self.assistant_page = ScaleDevelopmentPage(state)
        self.tabs.addTab(self.assistant_page, "Development assistant")
        self.score = ScalePage(state)
        self.tabs.addTab(self.score, "Score definition")
        lay.addWidget(self.tabs)


class ScaleShortcut(QWidget):
    """Dataset Explorer > "Scale scoring": a shortcut to the Scale Development workspace (no second editor)."""

    def __init__(self, state: Any, parent: QWidget | None = None):
        super().__init__(parent)
        self.state = state
        lay = QVBoxLayout(self)
        note = QLabel("Scale scoring (versioned scale definitions, row-level audit preview, confirmed scores as derived "
                      f"variables) is in the {WORKSPACE_TITLE} workspace > Score definition.")
        note.setWordWrap(True)
        lay.addWidget(note)
        self.open_btn = QPushButton(f"Open {WORKSPACE_TITLE}")
        self.open_btn.setAccessibleName(f"Open the {WORKSPACE_TITLE} workspace")
        self.open_btn.clicked.connect(lambda: state.open_preconfigured.emit(WORKSPACE_TITLE, {}))
        lay.addWidget(self.open_btn)
        lay.addStretch()
