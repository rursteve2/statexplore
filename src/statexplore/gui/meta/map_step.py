"""Step 2, Map: which column holds what, the first rows, the calculation of one row, and the direction of the comparison."""
from __future__ import annotations

from typing import Any

import pandas as pd
from PySide6.QtCore import QStringListModel, Qt
from PySide6.QtWidgets import (QCheckBox, QDoubleSpinBox, QFormLayout, QGridLayout, QHBoxLayout, QPushButton, QSpinBox, QSplitter,
                               QVBoxLayout, QWidget)

from ...analysis.meta.model import BINARY_ROLES, CONTINUOUS_ROLES
from ..widgets.layout import section_scroll
from . import wording as W
from .controller import names_of
from .parts import Panel, combo, label, pick, quiet, say, status_label
from .tables import StudyTable

NONE = "(not assigned)"
NUMERIC = (*BINARY_ROLES, *CONTINUOUS_ROLES, "yi", "se", "vi", "ci_low", "ci_high")


class MapPanel(Panel):
    def __init__(self, ctl: Any):
        super().__init__(ctl)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        self.split = QSplitter(Qt.Horizontal)
        lay.addWidget(self.split, 1)
        left = QWidget()
        L = QVBoxLayout(left)
        L.addWidget(label("One row of the table is one study. State what each column holds. Suggestions come from the column names; "
                          "please check them.", "guide"))
        self.suggestion = status_label("Suggested columns")
        L.addWidget(self.suggestion)
        self.use = QPushButton("Use these suggestions")
        self.use.clicked.connect(self._use)
        L.addWidget(self.use, 0, Qt.AlignLeft)
        # ---- how the numbers are given ----
        opts = QFormLayout()
        opts.setRowWrapPolicy(QFormLayout.WrapLongRows)
        self.totals = combo("What the total columns hold", ((False, "All participants of the group"),
                                                            (True, "Only participants without the event")))
        self.totals.activated.connect(lambda _i: self.change(totals_are_nonevents=self.totals.currentData()))
        self.scale = combo("Scale of the published effects", (
            ("difference", "Differences (no effect = 0)"), ("ratio", "Ratios (no effect = 1)"),
            ("log_ratio", "Logarithms of ratios (no effect = 0)")))
        self.scale.activated.connect(lambda _i: self.change(scale=self.scale.currentData()))
        self.unc = combo("Kind of uncertainty", (("se", "Standard error"), ("variance", "Variance"),
                                                 ("ci", "Confidence limits")))
        self.unc.activated.connect(lambda _i: self.change(uncertainty=self.unc.currentData()))
        self.ci_level = quiet(QDoubleSpinBox())
        self.ci_level.setRange(50, 99.9)
        self.ci_level.setDecimals(1)
        self.ci_level.setSuffix(" %")
        self.ci_level.setKeyboardTracking(False)
        self.ci_level.setAccessibleName("Level of the published limits")
        self.ci_level.valueChanged.connect(lambda v: self.change(ci_level=round(v / 100, 6)))
        self.decimals = quiet(QSpinBox())
        self.decimals.setRange(-1, 15)
        self.decimals.setSpecialValueText("As in the data")
        self.decimals.setKeyboardTracking(False)
        self.decimals.setAccessibleName("Decimals of the published limits")
        self.decimals.valueChanged.connect(lambda v: self.change(ci_decimals=None if v < 0 else v))
        self.is_md = QCheckBox("These are mean differences in the original unit")
        self.is_md.toggled.connect(lambda on: self.change(generic_mean_difference=on))
        self.rows: dict[str, tuple[QWidget, ...]] = {}
        for key, text, w in (("totals", "Total columns hold", self.totals), ("scale", "The effects are", self.scale),
                             ("unc", "Uncertainty is given as", self.unc), ("level", "Level of the limits", self.ci_level),
                             ("dec", "Decimals of the limits", self.decimals), ("md", "", self.is_md)):
            head = label(text)
            head.setBuddy(w)
            opts.addRow(head, w)
            self.rows[key] = (head, w)
        L.addLayout(opts)
        # ---- roles ----
        self.columns = QStringListModel([NONE])
        self.combos: dict[str, Any] = {}
        self.detected: dict[str, Any] = {}
        self.role_rows: dict[str, tuple[QWidget, ...]] = {}
        L.addWidget(label("Needed columns", "metaHead"))
        L.addLayout(self._grid(("study", *NUMERIC)))
        L.addWidget(label("Optional columns", "metaHead"))
        L.addWidget(label("They let the program find studies that must not be counted twice or combined.", "guide"))
        L.addLayout(self._grid(W.OPTIONAL_ROLES))
        L.addStretch()
        self.split.addWidget(section_scroll(left, 430))
        # ---- right: direction, rows, calculation ----
        right = QWidget()
        R = QVBoxLayout(right)
        R.addWidget(label("Direction of the comparison", "metaHead"))
        self.direction = label("", "metaBox", "Direction of the comparison")
        R.addWidget(self.direction)
        row = QHBoxLayout()
        self.confirm = QCheckBox("Yes, this direction is right")
        self.confirm.toggled.connect(lambda on: self.change(direction_confirmed=on))
        self.swap = QPushButton("Exchange the two groups")
        self.swap.setAccessibleDescription("Turns the comparison around. You then confirm the direction again.")
        self.swap.clicked.connect(lambda: self.change(swap_arms=not self.ctl.syn.swap_arms))
        row.addWidget(self.confirm)
        row.addWidget(self.swap)
        row.addStretch()
        R.addLayout(row)
        self.problem = status_label("Problem with the columns")
        R.addWidget(self.problem)
        self.table_head = label("Studies", "metaHead")
        R.addWidget(self.table_head)
        self.table = StudyTable("First rows of the study table")
        self.table.selectionModel().currentRowChanged.connect(lambda *_: self._formula())
        R.addWidget(self.table, 1)
        self.formula = status_label("Calculation of the selected study")
        R.addWidget(self.formula)
        self.split.addWidget(right)
        self.split.setStretchFactor(0, 2)
        self.split.setStretchFactor(1, 3)
        self.split.setSizes([500, 700])

    def _grid(self, roles: tuple[str, ...]) -> QGridLayout:
        g = QGridLayout()
        g.setColumnStretch(1, 1)
        for i, role in enumerate(roles):
            head = label(W.ROLE_TEXT[role])
            c = combo(W.ROLE_TEXT[role])
            c.setModel(self.columns)
            c.activated.connect(lambda _i, r=role: self._assign({r: self.combos[r].currentText()}))
            info = label("", "guide")
            head.setBuddy(c)
            g.addWidget(head, 2 * i, 0)
            g.addWidget(c, 2 * i, 1)
            g.addWidget(info, 2 * i + 1, 1)
            if role in W.ROLE_WHY:
                c.setAccessibleDescription(W.ROLE_WHY[role])
            self.combos[role], self.detected[role], self.role_rows[role] = c, info, (head, c, info)
        return g

    def _assign(self, new: dict[str, str]) -> None:
        cols = {**self.ctl.syn.columns, **{r: ("" if c == NONE else c) for r, c in new.items()}}
        self.change(columns={r: c for r, c in cols.items() if c})

    def _suggested(self) -> dict[str, str]:
        ds, s = self.ctl.dataset, self.ctl.syn
        if ds is None:
            return {}
        taken = {c for c in s.columns.values()}
        return {r: c for r, c in W.suggest(s, ds.names()).items() if not s.columns.get(r) and c not in taken}

    def _use(self) -> None:
        self._assign(self._suggested())

    def _describe(self, role: str, name: str) -> str:
        """Detected type and missing values of an assigned column."""
        ds = self.ctl.dataset
        if name not in ds.variables:
            return "This column is not in the data."
        col = ds.analysis_column(name)
        gone, codes = int(col.isna().sum()), int(ds.user_missing_mask(name).sum())
        numeric = col.dtype.kind in "biuf"
        odd = 0 if numeric or role not in NUMERIC else int((pd.to_numeric(col, errors="coerce").isna() & col.notna()).sum())
        kind = "Numbers" if numeric else "Numbers stored as text" if role in NUMERIC and not odd else "Text"
        out = f"{kind}, {gone} of {len(col)} missing"
        if codes:
            out += f" ({codes} by a missing-value code)"
        return out + (f". {odd} entries are not numbers" if odd else "")

    def load(self) -> None:
        s, ds = self.ctl.syn, self.ctl.dataset
        names = [NONE, *(ds.names() if ds is not None else [])]
        if self.columns.stringList() != names:
            self.columns.setStringList(names)
        need = s.required_roles()
        for role, c in self.combos.items():
            on = role in need or role in W.OPTIONAL_ROLES
            col = s.columns.get(role, "")
            for w in self.role_rows[role]:
                w.setVisible(on)
            if on:
                if col and col not in names:
                    c.setCurrentIndex(-1)
                    c.setPlaceholderText(f"{col} (not in the data)")
                else:
                    c.setCurrentText(col or NONE)
                info = self._describe(role, col) if col and ds is not None else (
                    "Needed" if role in need else W.ROLE_WHY[role][0].upper() + W.ROLE_WHY[role][1:])
                self.detected[role].setText(info)
        gen, ci = s.kind == "generic", s.kind == "generic" and s.uncertainty == "ci"
        for key, on in (("totals", s.kind == "binary"), ("scale", gen), ("unc", gen), ("level", ci), ("dec", ci),
                        ("md", gen and s.scale == "difference")):
            for w in self.rows[key]:
                w.setVisible(on)
        pick(self.totals, s.totals_are_nonevents)
        pick(self.scale, s.scale)
        pick(self.unc, s.uncertainty)
        self.ci_level.setValue(100 * s.ci_level)
        self.decimals.setValue(-1 if s.ci_decimals is None else s.ci_decimals)
        self.is_md.setChecked(s.generic_mean_difference)
        sug = self._suggested()
        say(self.suggestion, "Suggested: " + "; ".join(f"{W.ROLE_TEXT[r]} = {c}" for r, c in sug.items()) if sug else "")
        self.use.setVisible(bool(sug))
        # ---- right side ----
        ck, ref = self.ctl.check()
        ready = ck is not None
        first = next((r for r in ck.rows if r.cells), None) if ready else None
        self.direction.setText(W.direction(s, first) if ready else "Assign the needed columns first.")
        self.confirm.setEnabled(ready)
        self.confirm.setChecked(s.direction_confirmed)
        self.swap.setEnabled(ready)
        say(self.problem, "" if ref is None else f"{ref.reason}: {names_of(ref)}.")
        if ready:
            at = self.table.rows()
            self.table.set_check(ck)
            self.table_head.setText("Studies: entered values and calculated effect")
            if not (at and self.table.go_to(at[0])) and ck.rows:
                self.table.go_to(ck.rows[0].row)
        else:
            self.table.show_raw(ds)
            self.table_head.setText("First 50 rows of the data")
        if ready and any(i.rid == "meta.map.participants" for i in ck.issues):
            say(self.problem, "This looks like one row per participant. A meta-analysis needs one row per study. "
                              "See the Check step.")
        self._formula()

    def _formula(self) -> None:
        ck = self.table.check
        rows = self.table.rows()
        r = next((r for r in ck.rows if r.row == rows[0]), None) if ck is not None and rows else None
        say(self.formula, "\n".join(W.formula(ck.synthesis, r)) if r is not None else "")
