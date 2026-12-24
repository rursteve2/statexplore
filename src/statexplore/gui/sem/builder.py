"""Guided CFA / SEM builder: factors by assigning indicators, regressions, covariances, groups, item treatment and the
estimation options, written into the shared SemModel through SemController.apply (validated by the foundation).

The builder edits a draft (BuilderDraft) that is read from the current model and merged back into it: parameters the
builder does not show (variances, intercepts, fixed values, labels, start values, defined parameters, constraints)
are kept exactly, so builder -> model -> builder is lossless. Variables are named by their dataset `name`; the table
shows the original label and display name next to it. Identifier-like / excluded / text / date columns are listed but
cannot be chosen as indicators (the foundation refuses them too: sem.model.id_as_indicator).
"""
from __future__ import annotations

import copy
from dataclasses import dataclass, field, replace
from typing import Any

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QAbstractItemView, QCheckBox, QComboBox, QFormLayout, QGridLayout, QGroupBox, QHBoxLayout, QHeaderView, QLabel,
    QLineEdit, QListWidget, QListWidgetItem, QPushButton, QTableWidget, QTableWidgetItem, QTreeWidget, QTreeWidgetItem,
    QVBoxLayout, QWidget,
)

from ...analysis.sem.estimators import ESTIMATORS
from ...analysis.sem.model import GROUP_EQUAL, Param, SemModel
from ...analysis.sem.refusals import SemRefused
from ...analysis.sem.syntax import fmt_number
from ...core.variables import Measure, Role, Storage

TREAT = {"continuous": "continuous", "ordered": "ordered (WLSMV)",
         "explicit": "codes analysed as continuous (explicit)", "undeclared": "not declared"}
MISSING_TEXT = {"listwise": "complete cases (listwise)", "fiml": "full-information ML (FIML, MAR)"}
SCALING_TEXT = {"marker": "marker indicator (first loading = 1)", "unit_variance": "unit factor variance (std.lv)"}


# ---- variables --------------------------------------------------------------------------------------------------------

def ineligible_reason(ds: Any, name: str) -> str:
    """Why a dataset variable cannot be an indicator / outcome ("" = it can). Mirrors binding._check_variables."""
    from ...analysis.sem.binding import _looks_like_id

    from ...analysis.sem.model import _BAD_NAME

    v = ds.var(name)
    if _BAD_NAME.search(name):
        return "name with a backtick / line break / control character (rename the column to use it)"
    if v.role is Role.EXCLUDED:
        return "excluded variable"
    if _looks_like_id(v):
        return "identifier (ID / cluster role, or the name / label marks an identifier)"
    if v.storage is Storage.DATETIME:
        return "date / time"
    if v.storage is Storage.STRING:
        return "text values"
    return ""


def sequential_note(ds: Any, name: str) -> bool:
    """True for a numeric column of distinct consecutive integers (binding.sequential_id): usable only after the user
    confirms it is a measurement (option not_identifiers)."""
    from ...analysis.sem.binding import sequential_id

    return not ineligible_reason(ds, name) and sequential_id(ds, name)


def group_candidates(ds: Any) -> list[str]:
    from ...analysis.sem.binding import _looks_like_id

    out = []
    for n, v in ds.variables.items():
        if v.role is Role.EXCLUDED or v.storage is Storage.DATETIME or _looks_like_id(v):
            continue
        if v.is_categorical or v.storage is Storage.STRING:
            out.append(n)
    return out


def reverse_text(ds: Any, name: str) -> str:
    """Raw / reverse-scored mapping of a variable (derived `reverse` / `scale_score`, declared coding direction)."""
    bits = []
    spec = ds.derived.get(name) if ds.is_derived(name) else None
    if spec is not None and spec.op == "reverse":
        p = spec.params
        n = lambda v: fmt_number(float(v)) if isinstance(v, (int, float)) and not isinstance(v, bool) else str(v)  # noqa: E731
        bits.append(f"reverse-scored from {spec.sources[0]} ({n(p.get('min'))} + {n(p.get('max'))} - x)")
    elif spec is not None and spec.op == "scale_score":
        bits.append(f"scale score of {', '.join(spec.sources)}")
    elif spec is not None:
        bits.append(f"derived ({spec.op})")
    else:
        bits.append("raw")
    if ds.var(name).coding_direction:
        bits.append(f"coding: {ds.var(name).coding_direction}")
    return "; ".join(bits)


# ---- draft <-> model ----------------------------------------------------------------------------------------------------

@dataclass
class BuilderDraft:
    factors: list[tuple[str, list[str]]] = field(default_factory=list)
    regressions: list[tuple[str, str]] = field(default_factory=list)       # (outcome, predictor)
    covariances: list[tuple[str, str]] = field(default_factory=list)
    treatment: dict[str, str] = field(default_factory=dict)                # observed -> TREAT key
    estimator: str = "ML"
    missing: str = "listwise"
    scaling: str = "marker"
    group: str | None = None
    group_equal: tuple[str, ...] = ()
    not_identifiers: list[str] = field(default_factory=list)   # confirmed measurements despite sequential values

    def observed(self) -> list[str]:
        lat = {f for f, _ in self.factors}
        out: list[str] = []
        for x in [i for _, ind in self.factors for i in ind] + [n for pair in self.regressions + self.covariances
                                                                 for n in pair]:
            if x not in lat and x not in out:
                out.append(x)
        return out

    def params(self) -> list[Param]:
        ps = [Param("=~", f, i) for f, ind in self.factors for i in ind]
        ps += [Param("~", y, x) for y, x in self.regressions]
        ps += [Param("~~", a, b) for a, b in self.covariances]
        return ps


def _managed(p: Param) -> bool:
    return p.op in ("=~", "~") or (p.op == "~~" and p.lhs != p.rhs)


def draft_from_model(model: SemModel | None) -> BuilderDraft:
    d = BuilderDraft()
    if model is None:
        return d
    fac: dict[str, list[str]] = {}
    for p in model.params:
        if p.op == "=~":
            fac.setdefault(p.lhs, []).append(p.rhs)
        elif p.op == "~":
            d.regressions.append((p.lhs, p.rhs))
        elif p.op == "~~" and p.lhs != p.rhs:
            d.covariances.append((p.lhs, p.rhs))
    d.factors = list(fac.items())
    o = model.options
    for n in model.observed():
        d.treatment[n] = "ordered" if n in o.ordered else "explicit" if n in o.treat_continuous else "continuous"
    d.estimator, d.missing, d.scaling, d.group, d.group_equal = o.estimator, o.missing, o.scaling, o.group, o.group_equal
    d.not_identifiers = list(o.not_identifiers)
    return d


OPTION_FIELDS = ("estimator", "missing", "scaling", "group", "group_equal")


def rebase_draft(origin: BuilderDraft, draft: BuilderDraft, new_origin: BuilderDraft) -> BuilderDraft:
    """Carry the user's unapplied builder edits (origin -> draft) onto a model that changed in another view
    (new_origin): additions and removals of indicators / paths / covariances, changed treatments and options. Nothing
    the other view changed is reverted."""
    def ind(d: BuilderDraft) -> list[tuple[str, str]]:
        return [(f, i) for f, xs in d.factors for i in xs]

    out = BuilderDraft(factors=[(f, list(xs)) for f, xs in new_origin.factors],
                       regressions=list(new_origin.regressions), covariances=list(new_origin.covariances),
                       treatment=dict(new_origin.treatment), not_identifiers=list(new_origin.not_identifiers),
                       **{k: getattr(new_origin, k) for k in OPTION_FIELDS})
    removed = set(ind(origin)) - set(ind(draft))
    out.factors = [(f, [i for i in xs if (f, i) not in removed]) for f, xs in out.factors]
    for f, i in ind(draft):
        if (f, i) in set(ind(origin)):
            continue
        for k, (g, xs) in enumerate(out.factors):
            if g == f:
                if i not in xs:
                    xs.append(i)
                break
        else:
            out.factors.append((f, [i]))
    out.factors = [(f, xs) for f, xs in out.factors if xs]
    for attr, sym in (("regressions", False), ("covariances", True)):
        norm = (lambda t: tuple(sorted(t))) if sym else (lambda t: t)  # noqa: E731
        o_set, d_set = {norm(t) for t in getattr(origin, attr)}, {norm(t) for t in getattr(draft, attr)}
        cur = [t for t in getattr(out, attr) if not (norm(t) in o_set and norm(t) not in d_set)]
        have = {norm(t) for t in cur}
        cur += [t for t in getattr(draft, attr) if norm(t) not in o_set and norm(t) not in have]
        setattr(out, attr, cur)
    for n, t in draft.treatment.items():
        if origin.treatment.get(n) != t:
            out.treatment[n] = t
    for k in OPTION_FIELDS:
        if getattr(draft, k) != getattr(origin, k):
            setattr(out, k, getattr(draft, k))
    for n in set(draft.not_identifiers) - set(origin.not_identifiers):
        out.not_identifiers.append(n)
    out.not_identifiers = [n for n in out.not_identifiers if n not in set(origin.not_identifiers) -
                           set(draft.not_identifiers)]
    return out


def model_from_draft(draft: BuilderDraft, base: SemModel | None) -> SemModel:
    """Merge the draft into `base`: shown parameters are taken from the draft (an existing parameter keeps its
    modifiers and its position), the others are kept unchanged. Not validated here (SemController.apply does). An
    ordinal / binary / nominal item left "not declared" is listed nowhere, so the foundation refuses it
    (sem.model.ordinal_undeclared): its treatment is never chosen for the user."""
    base = base or SemModel()
    want = draft.params()
    keys = {p.key() for p in want}
    have = {p.key() for p in base.params}
    params = [p for p in base.params if not _managed(p) or p.key() in keys]
    params += [p for p in want if p.key() not in have]
    obs = draft.observed()
    ordered = tuple(n for n in obs if draft.treatment.get(n) == "ordered")
    explicit = tuple(n for n in obs if draft.treatment.get(n) == "explicit")
    o = base.options
    same_group = draft.group == o.group
    opts = replace(o, estimator=draft.estimator, missing=draft.missing, scaling=draft.scaling, group=draft.group,
                   group_levels=o.group_levels if same_group else None,
                   group_equal=tuple(draft.group_equal) if draft.group else (),
                   group_partial=o.group_partial if draft.group and same_group else (),
                   ordered=ordered, treat_continuous=explicit,
                   not_identifiers=tuple(n for n in draft.not_identifiers if n in obs))
    return replace(base, params=tuple(params), options=opts)


# ---- widget -------------------------------------------------------------------------------------------------------------

class SemBuilder(QWidget):
    """The guided builder. `apply_requested` is emitted with the merged model; the page applies it."""
    apply_requested = Signal(object)

    def __init__(self, controller: Any):
        super().__init__()
        self.ctl = controller
        self.draft = BuilderDraft()
        self._origin = BuilderDraft()          # the model as last loaded: draft != origin = unapplied edits
        self._refused: BuilderDraft | None = None   # the draft as it was when its Apply was refused
        lay = QVBoxLayout(self)
        lay.setContentsMargins(4, 4, 4, 4)
        self.ds_label = QLabel("")
        self.ds_label.setWordWrap(True)
        lay.addWidget(self.ds_label)
        # dataset variables
        self.vars = QTableWidget(0, 5)
        self.vars.setHorizontalHeaderLabels(["Variable", "Label", "Measure", "Mapping", "Use"])
        self.vars.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.vars.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.vars.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.vars.verticalHeader().setVisible(False)
        self.vars.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        self.vars.horizontalHeader().setStretchLastSection(True)
        self.vars.setMinimumHeight(150)
        self.vars.setAccessibleName("Dataset variables")
        lay.addWidget(QLabel("Dataset variables (select rows, then assign them):"))
        lay.addWidget(self.vars, 2)
        self.confirm_btn = QPushButton("Confirm: not an ID")
        self.confirm_btn.setToolTip("For numeric columns whose values are distinct consecutive integers (they look "
                                    "like a record number / ID): use them only after confirming they are measurements")
        self.confirm_btn.clicked.connect(lambda: self.confirm_not_identifiers(self.selected_variables()))
        lay.addWidget(self.confirm_btn)
        # factors
        fbox = QGroupBox("Factors (latent variables) and their indicators")
        fl = QVBoxLayout(fbox)
        row = QHBoxLayout()
        self.factor_name = QLineEdit()
        self.factor_name.setPlaceholderText("new factor name, e.g. Attitude")
        self.factor_name.setAccessibleName("New factor name")
        self.add_factor_btn = QPushButton("Add factor (selected rows)")
        self.add_factor_btn.clicked.connect(self._add_factor)
        row.addWidget(self.factor_name, 1)
        row.addWidget(self.add_factor_btn)
        fl.addLayout(row)
        self.tree = QTreeWidget()
        self.tree.setHeaderLabels(["Factor / indicator", "Treatment"])
        self.tree.setAccessibleName("Factors and indicators")
        self.tree.setMinimumHeight(130)
        fl.addWidget(self.tree)
        row = QHBoxLayout()
        self.assign_btn = QPushButton("Assign rows to factor")
        self.assign_btn.clicked.connect(self._assign)
        self.remove_btn = QPushButton("Remove")
        self.remove_btn.clicked.connect(self._remove_tree)
        row.addWidget(self.assign_btn)
        row.addWidget(self.remove_btn)
        fl.addLayout(row)
        lay.addWidget(fbox, 2)
        # structural part
        sbox = QGroupBox("Regressions and covariances")
        sg = QGridLayout(sbox)
        self.reg_y, self.reg_x = QComboBox(), QComboBox()
        self.reg_y.setAccessibleName("Outcome")
        self.reg_x.setAccessibleName("Predictor")
        self.add_reg_btn = QPushButton("Add regression")
        self.add_reg_btn.clicked.connect(self._add_reg)
        sg.addWidget(QLabel("Outcome"), 0, 0)
        sg.addWidget(self.reg_y, 0, 1)
        sg.addWidget(QLabel("~ predictor"), 0, 2)
        sg.addWidget(self.reg_x, 0, 3)
        sg.addWidget(self.add_reg_btn, 0, 4)
        self.cov_a, self.cov_b = QComboBox(), QComboBox()
        self.cov_a.setAccessibleName("Covariance first variable")
        self.cov_b.setAccessibleName("Covariance second variable")
        self.add_cov_btn = QPushButton("Add covariance")
        self.add_cov_btn.clicked.connect(self._add_cov)
        sg.addWidget(QLabel("Covariance"), 1, 0)
        sg.addWidget(self.cov_a, 1, 1)
        sg.addWidget(QLabel("~~"), 1, 2)
        sg.addWidget(self.cov_b, 1, 3)
        sg.addWidget(self.add_cov_btn, 1, 4)
        self.paths = QListWidget()
        self.paths.setAccessibleName("Regressions and covariances")
        self.paths.setMaximumHeight(90)
        sg.addWidget(self.paths, 2, 0, 1, 4)
        self.remove_path_btn = QPushButton("Remove")
        self.remove_path_btn.clicked.connect(self._remove_path)
        sg.addWidget(self.remove_path_btn, 2, 4, Qt.AlignTop)
        # v170/integ: treatment of observed variables that appear only in regressions / covariances (not indicators)
        self.path_treat = QTreeWidget()
        self.path_treat.setHeaderLabels(["Observed variable in paths", "Treatment"])
        self.path_treat.setAccessibleName("Treatment of path variables")
        self.path_treat.setRootIsDecorated(False)
        self.path_treat.setMaximumHeight(110)
        sg.addWidget(self.path_treat, 3, 0, 1, 5)
        lay.addWidget(sbox)
        # options
        obox = QGroupBox("Estimation")
        of = QFormLayout(obox)
        self.estimator = QComboBox()
        for k, e in ESTIMATORS.items():
            self.estimator.addItem(f"{k}: {e.title}", k)
        self.estimator.setAccessibleName("Estimator")
        self.estimator.currentIndexChanged.connect(self._estimator_changed)
        self.missing = QComboBox()
        self.missing.setAccessibleName("Missing data")
        self.missing.currentIndexChanged.connect(self._missing_note)
        self.missing_note = QLabel("")
        self.missing_note.setWordWrap(True)
        self.missing_note.setStyleSheet("color: #8a5300")
        self.scaling = QComboBox()
        for k, t in SCALING_TEXT.items():
            self.scaling.addItem(t, k)
        self.scaling.setAccessibleName("Factor scaling")
        self.group = QComboBox()
        self.group.setAccessibleName("Group variable")
        self.group.currentIndexChanged.connect(self._group_changed)
        of.addRow("Estimator", self.estimator)
        of.addRow("Missing data", self.missing)
        of.addRow(self.missing_note)
        of.addRow("Scaling", self.scaling)
        of.addRow("Groups", self.group)
        self.equal_box = QWidget()
        eg = QGridLayout(self.equal_box)
        eg.setContentsMargins(0, 0, 0, 0)
        self.equal: dict[str, QCheckBox] = {}
        for i, k in enumerate(GROUP_EQUAL):
            cb = QCheckBox(k)
            self.equal[k] = cb
            eg.addWidget(cb, i // 3, i % 3)
        of.addRow("Equal across groups", self.equal_box)
        lay.addWidget(obox)
        row = QHBoxLayout()
        self.apply_btn = QPushButton("Apply builder to model")
        self.apply_btn.setDefault(True)
        self.apply_btn.clicked.connect(self.request_apply)
        self.reload_btn = QPushButton("Reload from model")
        self.reload_btn.clicked.connect(self.load_model)
        row.addWidget(self.apply_btn)
        row.addWidget(self.reload_btn)
        lay.addLayout(row)
        self.note = QLabel("")
        self.note.setWordWrap(True)
        self.note.setAccessibleName("Builder note")
        self.note.setStyleSheet("color: #8a5300")
        lay.addWidget(self.note)
        self._estimator_changed()
        self.reload_dataset()

    # ---- dataset -------------------------------------------------------------------------------------------------
    def reload_dataset(self) -> None:
        ds = self.ctl.dataset
        self.vars.setRowCount(0)
        keep = self.group.currentData()
        self.group.blockSignals(True)
        self.group.clear()
        self.group.addItem("(single group)", None)
        if ds is None:
            self.ds_label.setText("Open a dataset to build a model.")
            self.group.blockSignals(False)
            return
        from pathlib import PureWindowsPath

        src = getattr(getattr(ds, "source", None), "path", "") or ""
        self.ds_label.setText(f"Dataset: {PureWindowsPath(src).name or 'open dataset'} "
                              f"({len(ds.raw):,} imported rows, {len(ds.variables)} variables)")
        for n, v in ds.variables.items():
            r = self.vars.rowCount()
            self.vars.insertRow(r)
            why = ineligible_reason(ds, n)
            label = v.label or (v.display_name if v.display_name != n else "")
            seq = not why and sequential_note(ds, n)
            use = ("no: " + why) if why else ("check: distinct 1..n values (ID?) - confirm to use" if seq else "yes")
            cells = [n, label, v.measure.value, reverse_text(ds, n), use]
            for c, t in enumerate(cells):
                it = QTableWidgetItem(t)
                it.setData(Qt.UserRole, n)
                it.setToolTip(f"{n} — {v.display_name}" + (f" — {v.label}" if v.label else "") + (f"\n{use}" if why
                                                                                                    or seq else ""))
                if why:
                    it.setFlags(Qt.ItemIsEnabled)          # visible, not selectable
                self.vars.setItem(r, c, it)
        for n in group_candidates(ds):
            self.group.addItem(ds.var(n).display_name + (f" ({n})" if ds.var(n).display_name != n else ""), n)
        self.group.setCurrentIndex(max(0, self.group.findData(keep)))
        self.group.blockSignals(False)
        self._refresh_choices()

    def selected_variables(self) -> list[str]:
        rows = sorted({i.row() for i in self.vars.selectedIndexes()})
        return [self.vars.item(r, 0).data(Qt.UserRole) for r in rows]

    def select_variables(self, names: list[str]) -> None:
        self.vars.clearSelection()
        for r in range(self.vars.rowCount()):
            if self.vars.item(r, 0).data(Qt.UserRole) in names:
                for c in range(self.vars.columnCount()):
                    self.vars.item(r, c).setSelected(True)

    # ---- draft edits ---------------------------------------------------------------------------------------------
    def add_factor(self, name: str, indicators: list[str]) -> None:
        name = name.strip()
        if not name or not indicators:
            return
        for i, (f, ind) in enumerate(self.draft.factors):
            if f == name:
                self.draft.factors[i] = (f, ind + [x for x in indicators if x not in ind])
                break
        else:
            self.draft.factors.append((name, list(indicators)))
        for x in indicators:
            self.draft.treatment.setdefault(x, self._default_treatment(x))
        self._render()

    def _default_treatment(self, n: str) -> str:
        ds = self.ctl.dataset
        if ds is not None and n in ds.variables and ds.var(n).measure in (Measure.ORDINAL, Measure.BINARY,
                                                                          Measure.NOMINAL):
            return "undeclared"         # never chosen for the user: ordered or explicit continuous treatment
        return "continuous"

    def _add_factor(self) -> None:
        self.add_factor(self.factor_name.text(), self.selected_variables())
        self.factor_name.clear()

    def _assign(self) -> None:
        it = self.tree.currentItem()
        if it is None:
            return
        fac = it.data(0, Qt.UserRole) if it.parent() is None else it.parent().data(0, Qt.UserRole)
        self.add_factor(fac, self.selected_variables())

    def _remove_tree(self) -> None:
        for it in self.tree.selectedItems():
            if it.parent() is None:
                f = it.data(0, Qt.UserRole)
                self.draft.factors = [(n, ind) for n, ind in self.draft.factors if n != f]
            else:
                f, x = it.parent().data(0, Qt.UserRole), it.data(0, Qt.UserRole)
                self.draft.factors = [(n, [i for i in ind if not (n == f and i == x)]) for n, ind in self.draft.factors]
        self.draft.factors = [(n, ind) for n, ind in self.draft.factors if ind]
        self._render()

    def add_regression(self, outcome: str, predictor: str) -> None:
        if outcome and predictor and (outcome, predictor) not in self.draft.regressions:
            self.draft.regressions.append((outcome, predictor))
            for x in (outcome, predictor):
                self.draft.treatment.setdefault(x, self._default_treatment(x))
            self._render()

    def add_covariance(self, a: str, b: str) -> None:
        if a and b and a != b and (a, b) not in self.draft.covariances and (b, a) not in self.draft.covariances:
            self.draft.covariances.append((a, b))
            for x in (a, b):
                self.draft.treatment.setdefault(x, self._default_treatment(x))
            self._render()

    def _add_reg(self) -> None:
        self.add_regression(self.reg_y.currentData(), self.reg_x.currentData())

    def _add_cov(self) -> None:
        self.add_covariance(self.cov_a.currentData(), self.cov_b.currentData())

    def _remove_path(self) -> None:
        for it in self.paths.selectedItems():
            kind, a, b = it.data(Qt.UserRole)
            if kind == "~":
                self.draft.regressions.remove((a, b))
            else:
                self.draft.covariances.remove((a, b))
        self._render()

    def confirm_not_identifiers(self, names: list[str]) -> None:
        """Explicit confirmation that sequential-looking numeric columns are measurements (option not_identifiers)."""
        ds = self.ctl.dataset
        for n in names:
            if ds is not None and sequential_note(ds, n) and n not in self.draft.not_identifiers:
                self.draft.not_identifiers.append(n)
        self._render()

    def set_treatment(self, name: str, treat: str) -> None:
        self.draft.treatment[name] = treat
        self._render()

    # ---- options -------------------------------------------------------------------------------------------------
    def _estimator_changed(self) -> None:
        """Only the estimator's registered missing-data choices can be picked; a current choice the new estimator does
        not offer is KEPT (never replaced silently): the note says so and Apply is refused by the foundation."""
        est = ESTIMATORS.get(self.estimator.currentData())
        keep = self.missing.currentData() or "listwise"
        self.missing.blockSignals(True)
        self.missing.clear()
        offered = est.missing if est else {}
        for k in MISSING_TEXT:
            self.missing.addItem(MISSING_TEXT[k] + ("" if k in offered else
                                                     f" (not available with {self.estimator.currentData()})"), k)
            if k not in offered:
                self.missing.model().item(self.missing.count() - 1).setEnabled(False)
        self.missing.setCurrentIndex(max(0, self.missing.findData(keep)))
        self.missing.blockSignals(False)
        self._missing_note()

    def offered_missing(self) -> list[str]:
        m = self.missing.model()
        return [self.missing.itemData(i) for i in range(self.missing.count()) if m.item(i).isEnabled()]

    def _missing_note(self) -> None:
        k = self.missing.currentData()
        if k is not None and k not in self.offered_missing():
            self.missing_note.setText(
                f"{MISSING_TEXT.get(k, k)} is not available with {self.estimator.currentData()}: it was kept, so "
                f"Apply is refused. Choose another missing-data treatment explicitly; the analysis N may change "
                f"(see Data preflight).")
        else:
            self.missing_note.setText("")

    def _group_changed(self) -> None:
        on = self.group.currentData() is not None
        self.equal_box.setEnabled(on)

    def _read_options(self) -> None:
        d = self.draft
        d.estimator = self.estimator.currentData() or "ML"
        d.missing = self.missing.currentData() or "listwise"
        d.scaling = self.scaling.currentData() or "marker"
        d.group = self.group.currentData()
        eq = tuple(k for k in GROUP_EQUAL if self.equal[k].isChecked()) if d.group else ()
        if set(eq) != set(d.group_equal) or len(eq) != len(d.group_equal):
            d.group_equal = eq                  # (an unchanged set keeps the model's order)

    def _write_options(self) -> None:
        d = self.draft
        for combo, val in ((self.estimator, d.estimator), (self.scaling, d.scaling)):
            combo.setCurrentIndex(max(0, combo.findData(val)))
        self._estimator_changed()
        self.missing.setCurrentIndex(max(0, self.missing.findData(d.missing)))
        if d.group is not None and self.group.findData(d.group) < 0:
            self.group.addItem(d.group, d.group)
        self.group.setCurrentIndex(max(0, self.group.findData(d.group)))
        for k, cb in self.equal.items():
            cb.setChecked(k in d.group_equal)
        self._group_changed()

    def set_options(self, **kw: Any) -> None:
        """Test / API helper: set estimator, missing, scaling, group, group_equal through the widgets."""
        self._read_options()
        for k, v in kw.items():
            setattr(self.draft, k, v)
        self._write_options()

    # ---- model ---------------------------------------------------------------------------------------------------
    def to_model(self) -> SemModel:
        self._read_options()
        return model_from_draft(self.draft, self.ctl.model)

    def request_apply(self) -> None:
        try:
            model = self.to_model()
        except SemRefused as e:                 # e.g. a column name that cannot be written in the syntax
            self.ctl.report_refusal(e, "builder")
            self._refused = copy.deepcopy(self.draft)
            return
        self.apply_requested.emit(model)
        # still unapplied after the request: it was refused (typed reason shown); remembered as such
        self._refused = copy.deepcopy(self.draft) if self.is_dirty() else None

    def is_dirty(self) -> bool:
        """Unapplied builder edits (the draft differs from the model as last loaded)."""
        self._read_options()
        return self.draft != self._origin

    def load_model(self) -> None:
        self.draft = draft_from_model(self.ctl.model)
        self._origin = copy.deepcopy(self.draft)
        self._refused = None
        self.note.setText("")
        self._write_options()
        self._render()

    def model_changed(self, source: str) -> None:
        """Follow a model change. Unapplied builder edits are never dropped silently: after an edit in another view
        they are carried onto the new model (rebase_draft) and labelled; opening another model version discards them
        with a note."""
        if source == "builder" or not self.is_dirty():
            self.load_model()
            return
        if source in ("select", "new", "project"):
            self.load_model()
            self.note.setText("Unapplied builder edits were discarded: another model version was opened.")
            return
        if self._refused is not None and self.draft == self._refused:
            self.load_model()
            self.note.setText(f"Your builder edit that was refused earlier was discarded when the model changed in "
                              f"another view ({source}); the builder now shows the model. Make the edit again to "
                              f"retry it.")
            return
        new_origin = draft_from_model(self.ctl.model)
        self.draft = rebase_draft(self._origin, self.draft, new_origin)
        self._origin = copy.deepcopy(new_origin)
        self._write_options()
        self._render()
        self.note.setText(f"Unapplied builder edits kept: the model changed in another view ({source}). "
                          f"Apply adds your edits to the new model; Reload from model discards them.")

    # ---- rendering -----------------------------------------------------------------------------------------------
    def _label(self, n: str) -> str:
        ds = self.ctl.dataset
        if ds is not None and n in ds.variables and ds.var(n).display_name != n:
            return f"{n} ({ds.var(n).display_name})"
        return n

    def _render(self) -> None:
        self.tree.clear()
        for i, (f, ind) in enumerate(self.draft.factors):
            top = QTreeWidgetItem([f, ""])
            top.setData(0, Qt.UserRole, f)
            self.tree.addTopLevelItem(top)
            for j, x in enumerate(ind):
                ch = QTreeWidgetItem([self._label(x) + ("  [marker]" if j == 0 and self.draft.scaling == "marker" and
                                                        not any(x == g for g, _ in self.draft.factors) else ""), ""])
                if x in self.draft.not_identifiers:
                    ch.setText(0, ch.text(0) + "  [confirmed: not an ID]")
                ch.setData(0, Qt.UserRole, x)
                top.addChild(ch)
                if x not in {g for g, _ in self.draft.factors}:
                    combo = QComboBox()
                    for k, t in TREAT.items():
                        combo.addItem(t, k)
                    combo.setCurrentIndex(max(0, combo.findData(self.draft.treatment.get(x, "continuous"))))
                    combo.setAccessibleName(f"Treatment of {x}")
                    combo.currentIndexChanged.connect(lambda _i, n=x, c=combo: self.draft.treatment.__setitem__(
                        n, c.currentData()))
                    self.tree.setItemWidget(ch, 1, combo)
            top.setExpanded(True)
        self.tree.resizeColumnToContents(0)
        self.path_treat.clear()
        ind = {i for _f, its in self.draft.factors for i in its} | {f for f, _ in self.draft.factors}
        for x in [n for n in self.draft.observed() if n not in ind]:
            it = QTreeWidgetItem([self._label(x), ""])
            it.setData(0, Qt.UserRole, x)
            self.path_treat.addTopLevelItem(it)
            combo = QComboBox()
            for k, t in TREAT.items():
                combo.addItem(t, k)
            combo.setCurrentIndex(max(0, combo.findData(self.draft.treatment.get(x, "continuous"))))
            combo.setAccessibleName(f"Treatment of {x}")
            combo.currentIndexChanged.connect(lambda _i, n=x, c=combo: self.draft.treatment.__setitem__(
                n, c.currentData()))
            self.path_treat.setItemWidget(it, 1, combo)
        self.path_treat.resizeColumnToContents(0)
        self.paths.clear()
        for y, x in self.draft.regressions:
            it = QListWidgetItem(f"{self._label(y)}  ~  {self._label(x)}   (regression)")
            it.setData(Qt.UserRole, ("~", y, x))
            self.paths.addItem(it)
        for a, b in self.draft.covariances:
            it = QListWidgetItem(f"{self._label(a)}  ~~  {self._label(b)}   (covariance)")
            it.setData(Qt.UserRole, ("~~", a, b))
            self.paths.addItem(it)
        self._refresh_choices()

    def _refresh_choices(self) -> None:
        ds = self.ctl.dataset
        names = [f for f, _ in self.draft.factors]
        if ds is not None:
            names += [n for n in ds.variables if not ineligible_reason(ds, n)]
        for combo in (self.reg_y, self.reg_x, self.cov_a, self.cov_b):
            keep = combo.currentData()
            combo.clear()
            for n in names:
                combo.addItem(self._label(n), n)
            combo.setCurrentIndex(max(0, combo.findData(keep)))
