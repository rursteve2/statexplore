"""Missing Data & Imputation workspace (v1.5.0 M01-M13 GUI; handoff 01 section 5, contract 03).

Tabs: Overview, Patterns, Diagnostics / MCAR, Imputation Plan, Run & Diagnostics, Imputation Sets, Pooled Analyses,
Sensitivity, Code & Audit. Every statistic comes from the service layer `statexplore.mi` (missingness, mcar, plan,
engine, store, diagnostics, mnar, routes, sensitivity, records); this page only collects choices, shows results and
stores them in the project. Rules kept here:

* a frozen view (mi.missingness.freeze_view) is the unit of work; a changed dataset makes it stale (mi.view.stale);
* OD11: a recommended plan is shown with its rationale, flags, the exact plan / estimand and the size / time estimate,
  and must be CONFIRMED before a run; any later edit withdraws the confirmation; m = 1 is refused; a budget refusal
  offers an explicit smaller plan that again needs confirmation (never a silent reduction);
* runs show progress and can be cancelled safely (cancel -> an explicitly incomplete set, never pooled); every async
  completion carries the project context of its request (gui.isolation) and is dropped after a project switch;
* row-level data are shown or exported only with explicit consent; deletion is explicit and keeps dependent results
  viewable (replay marked unavailable);
* every disabled control has a visible refusal line with a stable id (RefusalNote; GUI ids or MI capability ids);
* numbers through core.numfmt; stored result text under the v1.4 profile (statexplore.mi.results).
"""
from __future__ import annotations

import ast
import html
import json
import math
import threading
import uuid
from pathlib import Path
from typing import Any

from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtWidgets import (
    QAbstractItemView, QCheckBox, QComboBox, QDoubleSpinBox, QFormLayout, QGroupBox, QHBoxLayout, QLabel, QLineEdit,
    QListWidget, QListWidgetItem, QPlainTextEdit, QProgressBar, QPushButton, QScrollArea, QSpinBox, QTableWidget,
    QTableWidgetItem, QTabWidget, QTextBrowser, QVBoxLayout, QWidget,
)

from ...core import numfmt
from .. import isolation
from ..state import AppState
from ..teach_link import LessonRequest, learn_button, result_request
from ..widgets.payload_canvas import PayloadCanvas
from ..widgets.refusal_note import RefusalNote

SECTION = "Missing Data & Imputation"
WARN_CAP = 5     # code-type warnings shown after Freeze; the rest are summarised as "and N more" (SX151-MI-C6)
TABS = ("Overview", "Patterns", "Diagnostics / MCAR", "Imputation Plan", "Run & Diagnostics", "Imputation Sets",
        "Pooled Analyses", "Sensitivity", "Code & Audit")
MECHANISM_NOTE = ("These summaries and tests are exploratory, not a mechanism classifier: MAR and MNAR cannot be "
                  "distinguished from the observed data, and no test proves MCAR.")
MCAR_NOTE = "A nonsignificant Little's test does not prove MCAR (low power is common); a small p is evidence against MCAR."
CONSENT_SHOW = "I consent to show row-level values of this imputation on screen"
CONSENT_EXPORT = "I consent to export row-level data (original and / or imputed values)"
SENS_REFUSAL_IDS = {"delta_scale": "mi.mnar.unsupported_type", "invalid_delta": "mi.mnar.delta_invalid",
                    "duplicate_delta": "mi.mnar.delta_invalid", "empty_grid": "mi.mnar.delta_invalid",
                    "not_applicable": "mi.mnar.no_target", "grid_mismatch": "UI-MI-SENS-UNLOCKED"}


# ---- small helpers ----------------------------------------------------------------------------------------------------

def _f(v: Any, kind: str = "estimate") -> str:
    if v is None or (isinstance(v, float) and math.isnan(v)):
        return numfmt.MISSING
    if v == "Inf":
        return "Inf"
    return numfmt.fmt_num(v, kind=kind)


def _table(columns: list[str], rows: list[list[Any]], caption: str = "") -> str:
    head = "".join(f"<th>{html.escape(str(c))}</th>" for c in columns)
    body = "".join("<tr>" + "".join(f"<td>{html.escape(str(x))}</td>" for x in r) + "</tr>" for r in rows)
    cap = f"<p><b>{html.escape(caption)}</b></p>" if caption else ""
    return f"{cap}<table border='1' cellspacing='0' cellpadding='3'><tr>{head}</tr>{body}</table>"


def _p(text: str, bold: bool = False) -> str:
    t = html.escape(text)
    return f"<p><b>{t}</b></p>" if bold else f"<p>{t}</p>"


def _browser(name: str) -> QTextBrowser:
    b = QTextBrowser()
    b.setOpenLinks(False)
    b.setAccessibleName(name)
    return b


def _button(text: str, name: str = "") -> QPushButton:
    b = QPushButton(text)
    b.setAccessibleName(name or text.rstrip("…").strip())
    return b


_FUNCS = {"log", "exp", "sqrt", "abs"}


def parse_expr(text: str, names: list[str]):
    """A passive expression typed by the user -> mi.plan.Expr (closed grammar; never R text). ValueError if invalid."""
    from ...mi.plan import Expr

    try:
        tree = ast.parse(text.replace("^", "**"), mode="eval")
    except SyntaxError as e:
        raise ValueError(f"not an expression: {e.msg}") from None

    def conv(n: ast.AST) -> Expr:
        if isinstance(n, ast.BinOp):
            ops = {ast.Add: "__add__", ast.Sub: "__sub__", ast.Mult: "__mul__", ast.Div: "__truediv__",
                   ast.Pow: "__pow__"}
            op = ops.get(type(n.op))
            if op is None:
                raise ValueError("only + - * / ^ are allowed")
            return getattr(conv(n.left), op)(conv(n.right))
        if isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.USub) and isinstance(n.operand, ast.Constant):
            return Expr.const(-float(n.operand.value))
        if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)) and not isinstance(n.value, bool):
            return Expr.const(float(n.value))
        if isinstance(n, ast.Name):
            if n.id not in names:
                raise ValueError(f"unknown variable {n.id!r}")
            return Expr.var(n.id)
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in _FUNCS and len(n.args) == 1 \
                and not n.keywords:
            return Expr.fn(n.func.id, conv(n.args[0]))
        raise ValueError("only variables, numbers, + - * / ^ and log / exp / sqrt / abs are allowed")

    return conv(tree.body)


def _value(text: str, as_text: bool = False) -> Any:
    """A typed code: a number, or text (quotes stripped). `as_text` (the variable is stored as text) keeps the token
    as typed, so "01" stays the category "01" and is never read as the number 1 (v1.5.1, SX150-AUD-005)."""
    t = text.strip()
    if not as_text:
        try:
            return float(t)
        except ValueError:
            pass
    return t.strip("'\"")


def _is_text(ds: Any, name: str) -> bool:
    try:
        return ds is not None and name in ds.variables and ds.var(name).storage.value == "string"
    except Exception:       # noqa: BLE001 - an unknown name is refused later by freeze_view
        return False


def parse_codes(text: str, ds: Any = None) -> dict[str, list[Any]]:
    """'y = 999, -1; x = 88' -> {"y": [999.0, -1.0], "x": [88.0]}; codes of a text variable of `ds` stay text."""
    out: dict[str, list[Any]] = {}
    for part in [p for p in text.split(";") if p.strip()]:
        if "=" not in part:
            raise ValueError(f"{part.strip()!r}: write variable = code, code")
        k, v = part.split("=", 1)
        out[k.strip()] = [_value(x, _is_text(ds, k.strip())) for x in v.split(",") if x.strip()]
    return out


def parse_rules(text: str, ds: Any = None):
    """'preg: sex == 1; ...' -> [StructuralRule('preg', 'sex', '==', 1.0)] (FilterSpec operators); the value stays
    text when the condition variable of `ds` is stored as text."""
    from ...mi.missingness import StructuralRule

    out = []
    for part in [p for p in text.split(";") if p.strip()]:
        if ":" not in part:
            raise ValueError(f"{part.strip()!r}: write variable: condition_variable op value")
        var, cond = part.split(":", 1)
        toks = cond.split()
        if len(toks) == 2 and toks[1] in ("is_missing", "not_missing"):
            out.append(StructuralRule(var.strip(), toks[0], toks[1], None))
        elif len(toks) >= 3:
            out.append(StructuralRule(var.strip(), toks[0], toks[1], _value(" ".join(toks[2:]), _is_text(ds, toks[0]))))
        else:
            raise ValueError(f"{part.strip()!r}: write variable: condition_variable op value")
    return out


def parse_grid(text: str) -> list[dict[str, Any]]:
    """MI-R17 prediction grid 'x = 0, g = b; x = 1, g = b' -> [{"x": 0.0, "g": "b"}, ...]."""
    rows = []
    for part in [p for p in text.split(";") if p.strip()]:
        row = {}
        for kv in part.split(","):
            if "=" not in kv:
                raise ValueError(f"{kv.strip()!r}: write variable = value")
            k, v = kv.split("=", 1)
            row[k.strip()] = _value(v)
        rows.append(row)
    return rows


class _RunSignals(QObject):
    progress = Signal(object)


# ---- the page ---------------------------------------------------------------------------------------------------------

class MissingDataPage(QWidget):
    def __init__(self, state: AppState):
        super().__init__()
        self.state = state
        self.view = None                 # mi.missingness.FrozenView
        self.view_ctx = None             # isolation context of the frozen view
        self.rec = None                  # mi.plan.Recommendation
        self.plan = None                 # the plan shown (edited)
        self.flags: list = []
        self._flag_keys: set = set()
        self.hard = None                 # MIRefusal of the shown plan (assess), if any
        self.confirmed_id: str | None = None
        self.current_set = None          # mi.store.ImputationSet shown in Run / Sets / Pooled
        self.current_result = None       # AnalysisResult (mi_pooled) shown
        self.sens_result = None          # AnalysisResult (mi_sensitivity) shown
        self.sens_plan = None            # mi.sensitivity.SensitivityPlan (locked)
        self.mcar_result = None
        self.running: dict[str, Any] | None = None   # {"cancel", "ctx", "what"}
        self.stale_note = ""
        from ...mi.defaults import ResourceLimits

        self.limits = ResourceLimits()
        self.signals = _RunSignals()
        self.signals.progress.connect(self._on_progress)

        lay = QVBoxLayout(self)
        self.title = QLabel(SECTION)
        self.title.setObjectName("pageTitle")
        lay.addWidget(self.title)
        intro = QLabel("Describe missing values, plan and run multiple imputation, pool a fixed analysis and check its "
                       "sensitivity. The original data are never changed; imputation sets are stored separately.")
        intro.setWordWrap(True)
        lay.addWidget(intro)
        self.status = QLabel("")
        self.status.setWordWrap(True)
        self.status.setObjectName("hint")
        self.status.setAccessibleName("Missing data workspace status")
        self.status.setTextInteractionFlags(Qt.TextSelectableByMouse | Qt.TextSelectableByKeyboard)
        self.status.setTextFormat(Qt.PlainText)   # user text (variable names, codes) is never rich text (SX151-MI-C6)
        lay.addWidget(self.status)
        self.tabs = QTabWidget()
        self.tabs.setAccessibleName("Missing data workspace tabs")
        lay.addWidget(self.tabs, 1)
        self._build_overview()
        self._build_patterns()
        self._build_mcar()
        self._build_plan()
        self._build_run()
        self._build_sets()
        self._build_pooled()
        self._build_sensitivity()
        self._build_code()
        state.project_changed.connect(self._project_changed)
        state.metadata_changed.connect(self._data_changed)
        self._project_changed()

    # ===================================================================================================== layout
    def _scroll_tab(self, name: str) -> QVBoxLayout:
        host = QWidget()
        v = QVBoxLayout(host)
        area = QScrollArea()
        area.setWidgetResizable(True)
        area.setWidget(host)
        self.tabs.addTab(area, name)
        return v

    def _learn(self, lesson: str, make=None) -> QPushButton:
        return learn_button(self, SECTION, make or (lambda: None), surface_lesson=lesson,
                            surface_routes=[f"mi:{lesson.split('.')[-1]}"])

    def _build_overview(self) -> None:
        v = self._scroll_tab("Overview")
        box = QGroupBox("Frozen analysis view")
        f = QFormLayout(box)
        from ..widgets.variable_selector import VariableSelector

        self.var_select = VariableSelector(max_height=200)
        self.var_select.setAccessibleName("Variables of the missing-data view")
        f.addRow("Variables", self.var_select)
        self.declared_edit = QLineEdit()
        self.declared_edit.setPlaceholderText("optional: declared missing codes, e.g. y = 999, -1; x = 88")
        self.declared_edit.setAccessibleName("Declared missing codes")
        f.addRow("Declared missing codes", self.declared_edit)
        self.rules_edit = QLineEdit()
        self.rules_edit.setPlaceholderText("optional: structural (not applicable) cells, e.g. preg: sex == 1")
        self.rules_edit.setAccessibleName("Structural rules")
        f.addRow("Structural rules", self.rules_edit)
        row = QHBoxLayout()
        self.freeze_btn = _button("Freeze view and summarise")
        self.freeze_btn.clicked.connect(self.freeze)
        row.addWidget(self.freeze_btn)
        row.addWidget(self._learn("mi.MI01"))
        row.addStretch(1)
        f.addRow(row)
        self.freeze_note = RefusalNote("Freeze view")
        f.addRow(self.freeze_note)
        v.addWidget(box)
        self.overview_view = _browser("Missingness overview")
        self.overview_view.setMinimumHeight(320)
        v.addWidget(self.overview_view, 1)

    def _build_patterns(self) -> None:
        v = self._scroll_tab("Patterns")
        v.addWidget(self._learn("mi.MI01"))
        self.patterns_view = _browser("Missingness patterns")
        self.patterns_view.setMinimumHeight(220)
        v.addWidget(self.patterns_view)
        self.map_canvas = PayloadCanvas("Missingness map")
        v.addWidget(self.map_canvas)
        self.map_alt = QPlainTextEdit()
        self.map_alt.setReadOnly(True)
        self.map_alt.setAccessibleName("Missingness map: text alternative")
        self.map_alt.setMaximumHeight(140)
        v.addWidget(QLabel("Text alternative of the map (cells drawn):"))
        v.addWidget(self.map_alt)

    def _build_mcar(self) -> None:
        v = self._scroll_tab("Diagnostics / MCAR")
        v.addWidget(QLabel("Little's MCAR test on continuous variables of the frozen view:"))
        self.mcar_vars = QListWidget()
        self.mcar_vars.setAccessibleName("Variables for Little's test")
        self.mcar_vars.setMaximumHeight(140)
        v.addWidget(self.mcar_vars)
        row = QHBoxLayout()
        self.mcar_btn = _button("Run Little's MCAR test")
        self.mcar_btn.clicked.connect(self.run_mcar)
        row.addWidget(self.mcar_btn)
        row.addWidget(self._learn("mi.MI02"))
        row.addStretch(1)
        v.addLayout(row)
        self.mcar_note = RefusalNote("Little's MCAR test")
        v.addWidget(self.mcar_note)
        self.mcar_view = _browser("Little's MCAR test result")
        v.addWidget(self.mcar_view, 1)

    def _build_plan(self) -> None:
        v = self._scroll_tab("Imputation Plan")
        box = QGroupBox("What to impute")
        f = QFormLayout(box)
        self.target_list = QListWidget()
        self.target_list.setAccessibleName("Variables to impute (targets)")
        self.target_list.setMaximumHeight(130)
        f.addRow("Targets", self.target_list)
        self.aux_list = QListWidget()
        self.aux_list.setAccessibleName("Auxiliary variables (predictors only)")
        self.aux_list.setMaximumHeight(130)
        f.addRow("Auxiliaries", self.aux_list)
        self.purpose = QComboBox()
        self.purpose.addItem("inference (pooled analysis)", "inference")
        self.purpose.addItem("prediction (outcome never imputed)", "prediction")
        self.purpose.setAccessibleName("Purpose")
        f.addRow("Purpose", self.purpose)
        self.outcome = QComboBox()
        self.outcome.setAccessibleName("Analysis outcome")
        f.addRow("Analysis outcome", self.outcome)
        self.passive_edit = QLineEdit()
        self.passive_edit.setPlaceholderText("optional passive variables: bmi = w / h^2; ...")
        self.passive_edit.setAccessibleName("Passive variables")
        f.addRow("Passive variables", self.passive_edit)
        # v1.6.0 I01: the substantive analysis terms the imputation model must stay compatible with (PMM guidance)
        self.subst_edit = QLineEdit()
        self.subst_edit.setPlaceholderText("optional analysis terms to keep compatible: x*g; x^2")
        self.subst_edit.setAccessibleName("Substantive analysis terms (interactions / squares)")
        f.addRow("Analysis terms", self.subst_edit)
        # v1.6.0 I03: design-aware two-level imputation (mice 2l methods; cluster = a declared cluster / id key)
        self.cluster_combo = QComboBox()
        self.cluster_combo.setAccessibleName("Cluster variable for two-level imputation")
        f.addRow("Two-level: cluster", self.cluster_combo)
        self.level2_edit = QLineEdit()
        self.level2_edit.setPlaceholderText("level-2 (cluster-constant) targets: w, size")
        self.level2_edit.setAccessibleName("Level-2 targets (imputed once per cluster)")
        f.addRow("Two-level: level-2 targets", self.level2_edit)
        self.slopes_edit = QLineEdit()
        self.slopes_edit.setPlaceholderText("random slopes: y: x; b: x")
        self.slopes_edit.setAccessibleName("Random slopes of the two-level imputation models")
        f.addRow("Two-level: random slopes", self.slopes_edit)
        self.seed = QSpinBox()
        self.seed.setRange(1, 2147483647)
        self.seed.setValue(20261211)
        self.seed.setAccessibleName("Seed")
        f.addRow("Seed", self.seed)
        self.maxit = QSpinBox()
        self.maxit.setRange(1, 200)
        self.maxit.setValue(10)
        self.maxit.setAccessibleName("Iterations per chain")
        f.addRow("Iterations (maxit)", self.maxit)
        self.donors = QSpinBox()
        self.donors.setRange(1, 50)
        self.donors.setValue(5)
        self.donors.setAccessibleName("PMM donors")
        f.addRow("PMM donors", self.donors)
        self.max_m = QSpinBox()
        self.max_m.setRange(2, 500)
        self.max_m.setValue(self.limits.max_m)
        self.max_m.setAccessibleName("Resource limit: maximum m")
        self.max_m.setToolTip("Configurable resource limit (OD23): a larger recommended m is refused with an explicit "
                              "smaller alternative, never lowered silently.")
        f.addRow("Resource limit: max m", self.max_m)
        row = QHBoxLayout()
        self.recommend_btn = _button("Recommend plan")
        self.recommend_btn.clicked.connect(self.recommend)
        row.addWidget(self.recommend_btn)
        row.addWidget(self._learn("mi.MI03"))
        row.addStretch(1)
        f.addRow(row)
        self.recommend_note = RefusalNote("Recommend plan")
        f.addRow(self.recommend_note)
        v.addWidget(box)

        adj = QGroupBox("Adjust the plan (every change needs a new confirmation)")
        g = QFormLayout(adj)
        self.m_spin = QSpinBox()
        self.m_spin.setRange(1, 500)
        self.m_spin.setAccessibleName("Number of imputations m")
        g.addRow("m", self.m_spin)
        self.plan_maxit = QSpinBox()
        self.plan_maxit.setRange(1, 200)
        self.plan_maxit.setAccessibleName("Plan iterations")
        g.addRow("maxit", self.plan_maxit)
        self.plan_seed = QSpinBox()
        self.plan_seed.setRange(1, 2147483647)
        self.plan_seed.setAccessibleName("Plan seed")
        g.addRow("seed", self.plan_seed)
        self.target_table = QTableWidget(0, 5)
        self.target_table.setHorizontalHeaderLabels(["target (visit order)", "method", "donors", "lower", "upper"])
        self.target_table.setAccessibleName("Per-target methods, donors and bounds")
        self.target_table.setMinimumHeight(120)
        g.addRow("Targets", self.target_table)
        mv = QHBoxLayout()
        self.up_btn = _button("Visit earlier")
        self.down_btn = _button("Visit later")
        self.up_btn.clicked.connect(lambda: self._move_target(-1))
        self.down_btn.clicked.connect(lambda: self._move_target(+1))
        mv.addWidget(self.up_btn)
        mv.addWidget(self.down_btn)
        mv.addStretch(1)
        g.addRow(mv)
        self.pred_table = QTableWidget(0, 0)
        self.pred_table.setAccessibleName("Predictor matrix (rows: targets, columns: predictors)")
        self.pred_table.setMinimumHeight(120)
        g.addRow("Predictor matrix", self.pred_table)
        ar = QHBoxLayout()
        self.apply_btn = _button("Apply changes")
        self.apply_btn.clicked.connect(self.apply_changes)
        self.confirm_btn = _button("Confirm this plan")
        self.confirm_btn.clicked.connect(self.confirm)
        self.smaller_btn = _button("Use the smaller plan…")
        self.smaller_btn.clicked.connect(self.use_smaller)
        self.smaller_btn.setVisible(False)
        for b in (self.apply_btn, self.confirm_btn, self.smaller_btn):
            ar.addWidget(b)
        ar.addStretch(1)
        g.addRow(ar)
        self.plan_note = RefusalNote("Imputation plan")
        g.addRow(self.plan_note)
        # v1.6.0 I01: an explicit norm alternative of the PMM targets (a new plan: confirm and run it separately)
        nr = QHBoxLayout()
        self.norm_btn = _button("Make the norm alternative plan (PMM comparison)…")
        self.norm_btn.clicked.connect(self.make_norm_alternative)
        nr.addWidget(self.norm_btn)
        nr.addStretch(1)
        g.addRow(nr)
        self.norm_note = RefusalNote("Make the norm alternative plan")
        g.addRow(self.norm_note)
        self.guidance = None
        v.addWidget(adj)
        self.plan_view = _browser("Exact plan, rationale, flags and estimate")
        self.plan_view.setMinimumHeight(300)
        v.addWidget(self.plan_view, 1)

    def _build_run(self) -> None:
        v = self._scroll_tab("Run & Diagnostics")
        row = QHBoxLayout()
        self.run_btn = _button("Run imputation")
        self.run_btn.clicked.connect(lambda *_: self.run_imputation())
        self.cancel_btn = _button("Cancel run")
        self.cancel_btn.clicked.connect(self.cancel_run)
        self.cancel_btn.setEnabled(False)
        row.addWidget(self.run_btn)
        row.addWidget(self.cancel_btn)
        row.addWidget(self._learn("mi.MI10"))
        row.addStretch(1)
        v.addLayout(row)
        self.run_note = RefusalNote("Run imputation")
        v.addWidget(self.run_note)
        self.cancel_note = RefusalNote("Cancel run")
        v.addWidget(self.cancel_note)
        self.progress = QProgressBar()
        self.progress.setAccessibleName("Imputation progress")
        v.addWidget(self.progress)
        self.run_status = QLabel("")
        self.run_status.setWordWrap(True)
        self.run_status.setAccessibleName("Run status")
        self.run_status.setTextInteractionFlags(Qt.TextSelectableByMouse | Qt.TextSelectableByKeyboard)
        v.addWidget(self.run_status)
        dr = QHBoxLayout()
        self.diag_var = QComboBox()
        self.diag_var.setAccessibleName("Diagnostics variable")
        self.diag_kind = QComboBox()
        self.diag_kind.setAccessibleName("Diagnostics plot")
        for k in ("trace", "density", "ECDF", "histogram", "boxes", "categories"):
            self.diag_kind.addItem(k, k)
        self.diag_var.currentIndexChanged.connect(lambda _i: self._show_diagnostic())
        self.diag_kind.currentIndexChanged.connect(lambda _i: self._show_diagnostic())
        dr.addWidget(QLabel("Variable"))
        dr.addWidget(self.diag_var)
        dr.addWidget(QLabel("Plot"))
        dr.addWidget(self.diag_kind)
        dr.addStretch(1)
        v.addLayout(dr)
        self.diag_note = RefusalNote("Diagnostics plot")
        v.addWidget(self.diag_note)
        self.diag_canvas = PayloadCanvas("Imputation diagnostics plot")
        v.addWidget(self.diag_canvas)
        self.diag_alt = QPlainTextEdit()
        self.diag_alt.setReadOnly(True)
        self.diag_alt.setMaximumHeight(140)
        self.diag_alt.setAccessibleName("Diagnostics plot: text alternative")
        v.addWidget(self.diag_alt)
        self.review_edit = QLineEdit()
        self.review_edit.setPlaceholderText("review note for mice's logged events (required to acknowledge)")
        self.review_edit.setAccessibleName("Review note")
        self.review_btn = _button("Acknowledge logged events")
        self.review_btn.clicked.connect(self.acknowledge)
        rr = QHBoxLayout()
        rr.addWidget(self.review_edit, 1)
        rr.addWidget(self.review_btn)
        v.addLayout(rr)
        self.review_note = RefusalNote("Acknowledge logged events")
        v.addWidget(self.review_note)
        self.diag_view = _browser("Donors, events and failures")
        self.diag_view.setMinimumHeight(200)
        v.addWidget(self.diag_view, 1)

    def _build_sets(self) -> None:
        v = self._scroll_tab("Imputation Sets")
        v.addWidget(self._learn("mi.MI15"))
        self.sets_table = QTableWidget(0, 7)
        self.sets_table.setHorizontalHeaderLabels(["set", "status", "m completed / planned", "created", "plan",
                                                   "dependent results", "replay"])
        self.sets_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.sets_table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.sets_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.sets_table.setAccessibleName("Imputation sets of this project")
        self.sets_table.itemSelectionChanged.connect(self._set_selected)
        v.addWidget(self.sets_table)
        self.set_info = _browser("Selected imputation set")
        self.set_info.setMaximumHeight(160)
        v.addWidget(self.set_info)
        insp = QGroupBox("Inspect one completed dataset (row-level values)")
        il = QFormLayout(insp)
        self.inspect_i = QSpinBox()
        self.inspect_i.setRange(1, 500)
        self.inspect_i.setAccessibleName("Imputation number to inspect")
        il.addRow("Imputation", self.inspect_i)
        self.inspect_consent = QCheckBox(CONSENT_SHOW)
        il.addRow(self.inspect_consent)
        self.inspect_btn = _button("Show completed dataset")
        self.inspect_btn.clicked.connect(self.inspect)
        il.addRow(self.inspect_btn)
        self.inspect_note = RefusalNote("Show completed dataset")
        il.addRow(self.inspect_note)
        self.inspect_view = QTableWidget(0, 0)
        self.inspect_view.setAccessibleName("Completed dataset (first 200 rows)")
        self.inspect_view.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.inspect_view.setMinimumHeight(160)
        il.addRow(self.inspect_view)
        v.addWidget(insp)
        ex = QGroupBox("Export (explicit opt-in; staged folder with an inventory)")
        el = QFormLayout(ex)
        self.export_format = QComboBox()
        self.export_format.addItem("long format (.imp, .id, one file)", "long")
        self.export_format.addItem("one file per imputation", "individual")
        self.export_format.setAccessibleName("Export format")
        el.addRow("Format", self.export_format)
        self.export_original = QCheckBox("Include the original data (.imp = 0 / imputation_0_original.csv)")
        el.addRow(self.export_original)
        self.export_consent = QCheckBox(CONSENT_EXPORT)
        el.addRow(self.export_consent)
        self.export_folder = QLineEdit()
        self.export_folder.setAccessibleName("Export folder")
        self.export_folder.setPlaceholderText("folder for the new export folder")
        el.addRow("Into folder", self.export_folder)
        self.export_btn = _button("Export imputation set")
        self.export_btn.clicked.connect(lambda *_: self.export_set())
        el.addRow(self.export_btn)
        self.export_note = RefusalNote("Export imputation set")
        el.addRow(self.export_note)
        v.addWidget(ex)
        xt = QGroupBox("Add imputations (new independent streams; a NEW set with lineage, the parent is unchanged)")
        xl = QHBoxLayout(xt)
        self.extend_n = QSpinBox()
        self.extend_n.setRange(1, 500)
        self.extend_n.setValue(2)
        self.extend_n.setAccessibleName("Number of imputations to add")
        self.extend_btn = _button("Add imputations")
        self.extend_btn.clicked.connect(self.extend_set)
        xl.addWidget(self.extend_n)
        xl.addWidget(self.extend_btn)
        xl.addStretch(1)
        v.addWidget(xt)
        self.extend_note = RefusalNote("Add imputations")
        v.addWidget(self.extend_note)
        # v1.6.0 I01: side-by-side imputed values of the selected set and another set (e.g. pmm vs norm alternative)
        cb = QGroupBox("Compare imputed values with another set (e.g. the norm alternative of a PMM plan)")
        cl = QHBoxLayout(cb)
        self.cmp_set = QComboBox()
        self.cmp_set.setAccessibleName("Set to compare imputed values with")
        self.cmp_btn = _button("Compare imputed values")
        self.cmp_btn.clicked.connect(self.compare_imputed)
        cl.addWidget(self.cmp_set, 1)
        cl.addWidget(self.cmp_btn)
        v.addWidget(cb)
        self.cmp_note = RefusalNote("Compare imputed values")
        v.addWidget(self.cmp_note)
        de = QGroupBox("Delete")
        dl = QFormLayout(de)
        self.delete_confirm = QCheckBox("Confirm deletion: dependent results stay viewable; their replay becomes "
                                        "unavailable; the set is never recreated silently")
        dl.addRow(self.delete_confirm)
        self.delete_btn = _button("Delete imputation set")
        self.delete_btn.clicked.connect(self.delete_set)
        dl.addRow(self.delete_btn)
        self.delete_note = RefusalNote("Delete imputation set")
        dl.addRow(self.delete_note)
        v.addWidget(de)
        v.addStretch(1)

    def _build_pooled(self) -> None:
        v = self._scroll_tab("Pooled Analyses")
        top = QFormLayout()
        self.pool_set = QComboBox()
        self.pool_set.setAccessibleName("Imputation set for the pooled analysis")
        self.pool_set.currentIndexChanged.connect(lambda _i: self._pool_set_changed())
        top.addRow("Imputation set", self.pool_set)
        self.analysis = QComboBox()
        self.analysis.setAccessibleName("Analysis (MI route)")
        self.analysis.currentIndexChanged.connect(lambda _i: self._rebuild_analysis_form())
        top.addRow("Analysis", self.analysis)
        v.addLayout(top)
        self.route_label = QLabel("")
        self.route_label.setWordWrap(True)
        self.route_label.setAccessibleName("MI route of the analysis")
        v.addWidget(self.route_label)
        self.form_host = QWidget()
        self.form_layout = QVBoxLayout(self.form_host)
        self.form_layout.setContentsMargins(0, 0, 0, 0)
        v.addWidget(self.form_host)
        self.grid_edit = QLineEdit()
        self.grid_edit.setPlaceholderText("optional MI-R17 prediction grid: x = 0, g = b; x = 1, g = b")
        self.grid_edit.setAccessibleName("Prediction grid")
        v.addWidget(self.grid_edit)
        row = QHBoxLayout()
        self.pool_btn = _button("Run pooled analysis")
        self.pool_btn.clicked.connect(self.run_pooled)
        row.addWidget(self.pool_btn)
        self.pool_learn = learn_button(self, SECTION, self._lesson_request, surface_lesson="mi.MI09",
                                       surface_routes=["mi:MI09"])
        row.addWidget(self.pool_learn)
        row.addStretch(1)
        v.addLayout(row)
        self.pool_note = RefusalNote("Run pooled analysis")
        v.addWidget(self.pool_note)
        self.refused_view = QLabel("")
        self.refused_view.setWordWrap(True)
        self.refused_view.setAccessibleName("Refused MI routes")
        self.refused_view.setTextInteractionFlags(Qt.TextSelectableByMouse | Qt.TextSelectableByKeyboard)
        self.refused_view.setFocusPolicy(Qt.TabFocus)
        v.addWidget(self.refused_view)
        self._build_pooled_mixed(v)
        self._build_pooled_measure(v)
        hr = QHBoxLayout()
        self.history = QComboBox()
        self.history.setAccessibleName("Stored pooled results")
        self.history.activated.connect(lambda _i: self._show_history())
        hr.addWidget(QLabel("Stored pooled results"))
        hr.addWidget(self.history, 1)
        v.addLayout(hr)
        self.pooled_view = _browser("Pooled result")
        self.pooled_view.setMinimumHeight(360)
        v.addWidget(self.pooled_view, 1)
        # v1.6.0 I07: custom contrasts / joint tests / margin decisions on the shown result's coefficients
        from .mi_contrast_editor import ContrastEditor

        self.con_editor = ContrastEditor()
        self.con_editor.run_btn.clicked.connect(self.run_pooled_custom)
        for w in (self.con_editor.add_btn, self.con_editor.joint_add, self.con_editor.remove_btn):
            w.clicked.connect(lambda *_: self._sync_contrasts())
        v.addWidget(self.con_editor)
        self.slot_widgets: dict[str, Any] = {}
        self.option_widgets: dict[str, Any] = {}
        self._fill_analyses()

    def _build_pooled_mixed(self, v: QVBoxLayout) -> None:
        """v1.6.0 I04: a structured mixed model fitted in every completed dataset (two-level sets only)."""
        box = QGroupBox("Pooled mixed model: fixed effects (I04; needs a two-level imputation set)")
        f = QFormLayout(box)
        self.mx_outcome = QComboBox()
        self.mx_outcome.setAccessibleName("Mixed model outcome")
        f.addRow("Outcome", self.mx_outcome)
        self.mx_preds = QListWidget()
        self.mx_preds.setAccessibleName("Mixed model fixed predictors")
        self.mx_preds.setMaximumHeight(110)
        f.addRow("Fixed predictors", self.mx_preds)
        self.mx_group = QComboBox()
        self.mx_group.setAccessibleName("Mixed model grouping factor")
        f.addRow("Grouping factor", self.mx_group)
        self.mx_slopes = QLineEdit()
        self.mx_slopes.setPlaceholderText("random slopes (numeric predictors): x, time")
        self.mx_slopes.setAccessibleName("Mixed model random slopes")
        f.addRow("Random slopes", self.mx_slopes)
        self.mx_family = QComboBox()
        self.mx_family.setAccessibleName("Mixed model family")
        for val, lab in (("gaussian", "Gaussian LMM (lmer)"), ("binomial", "binary GLMM, logit (glmer, Laplace)"),
                         ("poisson", "Poisson GLMM, log (glmer, Laplace)"),
                         # OWN-160-17: listed so the typed refusal (reason + LMM / GLMM alternative) is visible
                         ("mmrm", "MMRM (residual covariance) - not available after MI"),
                         ("gee", "GEE (marginal model) - not available after MI")):
            self.mx_family.addItem(lab, val)
        f.addRow("Family", self.mx_family)
        self.mx_method = QComboBox()
        self.mx_method.setAccessibleName("Mixed model estimation method")
        self.mx_method.addItem("REML", "REML")
        self.mx_method.addItem("ML", "ML")
        f.addRow("Method (Gaussian)", self.mx_method)
        self.mx_btn = _button("Run pooled mixed model")
        self.mx_btn.clicked.connect(self.run_pooled_mixed)
        f.addRow(self.mx_btn)
        self.mx_note = RefusalNote("Run pooled mixed model")
        f.addRow(self.mx_note)
        f.addRow(QLabel("Fixed effects pooled by Rubin's rules with the large-sample df (complete-data df infinite); "
                        "variance components, ICC and likelihood criteria are not pooled."))
        v.addWidget(box)

    MEASURE_KINDS = (("score", "Scale score from imputed items (I02; pooled mean of the score)"),
                     ("alpha", "Cronbach's alpha (I05; pooled on ln(1 - alpha))"),
                     ("icc1", "ICC(1), balanced one-way design (I05; pooled on Fisher's z)"),
                     ("vc_oneway", "Variance components, balanced one-way design (I05; pooled on log scale)"),
                     ("efa", "Exploratory factor analysis after MI (I06; aligned summary, gated inference)"),
                     ("survey", "Survey-weighted regression (I08 feasibility route; gated)"))

    def _build_pooled_measure(self, v: QVBoxLayout) -> None:
        """v1.6.0 I02 / I05 / I06 / I08: routes that are not production analysis keys."""
        box = QGroupBox("Pooled measurement and survey routes (I02, I05, I06, I08)")
        f = QFormLayout(box)
        self.ms_kind = QComboBox()
        self.ms_kind.setAccessibleName("Measurement / survey route")
        for k, lab in self.MEASURE_KINDS:
            self.ms_kind.addItem(lab, k)
        f.addRow("Route", self.ms_kind)
        self.ms_vars = QListWidget()
        self.ms_vars.setAccessibleName("Items / predictors of the route")
        self.ms_vars.setMaximumHeight(110)
        f.addRow("Items / predictors", self.ms_vars)
        self.ms_outcome = QComboBox()
        self.ms_outcome.setAccessibleName("Outcome / score variable of the route")
        f.addRow("Outcome / score variable", self.ms_outcome)
        self.ms_cluster = QComboBox()
        self.ms_cluster.setAccessibleName("Cluster variable of the route")
        f.addRow("Cluster", self.ms_cluster)
        self.ms_scale = QComboBox()
        self.ms_scale.setAccessibleName("Confirmed scale definition")
        f.addRow("Scale definition (I02)", self.ms_scale)
        self.ms_factors = QSpinBox()
        self.ms_factors.setRange(1, 5)
        self.ms_factors.setValue(2)
        self.ms_factors.setAccessibleName("Number of factors")
        f.addRow("Factors (I06)", self.ms_factors)
        self.ms_inference = QCheckBox("pooled loading inference (released only if its calibration passed)")
        f.addRow(self.ms_inference)
        self.ms_design = {}
        for k in ("weight", "psu", "strata"):
            c = QComboBox()
            c.setAccessibleName(f"Survey design {k}")
            self.ms_design[k] = c
            f.addRow(f"Survey {k} (I08)", c)
        self.ms_btn = _button("Run pooled route")
        self.ms_btn.clicked.connect(self.run_pooled_measure)
        f.addRow(self.ms_btn)
        self.ms_note = RefusalNote("Run pooled route")
        f.addRow(self.ms_note)
        v.addWidget(box)

    def _fill_measure_form(self) -> None:
        s = self._pool_set_obj()
        ds = self._ds()
        keep = {w: w.currentData() for w in (self.ms_outcome, self.ms_cluster, self.ms_scale, *self.ms_design.values())}
        checked = {self.ms_vars.item(i).data(Qt.UserRole) for i in range(self.ms_vars.count())
                   if self.ms_vars.item(i).checkState() == Qt.Checked}
        for w in keep:
            w.clear()
        self.ms_vars.clear()
        if s is None or ds is None:
            return
        for vv in s.variables:
            n = vv["name"]
            label = ds.var(n).display_name if n in ds.variables else n
            it = QListWidgetItem(label)
            it.setData(Qt.UserRole, n)
            it.setFlags(it.flags() | Qt.ItemIsUserCheckable)
            it.setCheckState(Qt.Checked if n in checked else Qt.Unchecked)
            self.ms_vars.addItem(it)
            for w in (self.ms_outcome, self.ms_cluster, *self.ms_design.values()):
                w.addItem(label, n)
        if "total" not in [self.ms_outcome.itemData(i) for i in range(self.ms_outcome.count())]:
            for n in ds.names():
                if n not in [vv["name"] for vv in s.variables]:
                    self.ms_outcome.addItem(f"{ds.var(n).display_name} (score variable)", n)
        for name, versions in (getattr(ds, "scales", {}) or {}).items():
            for d in versions:
                self.ms_scale.addItem(f"{name} v{d.version}" + ("" if d.confirmed_by_user else " (unconfirmed)"),
                                      (name, d.version))
        for w, k in keep.items():
            i = w.findData(k) if k is not None else -1
            if i >= 0:
                w.setCurrentIndex(i)

    def run_pooled_measure(self) -> None:
        """Dispatch the I02 / I05 / I06 / I08 routes on the selected set (R thread for the R-based ones)."""
        from ...mi import factor_mi as FM, items as IT, results, routes as RT, survey_mi as SM, transformed as T

        if self.running is not None:
            return
        s, ds = self._pool_set_obj(), self._ds()
        if s is None or ds is None:
            self.ms_note.refuse("UI-MI-NO-SET", "Choose a complete imputation set first.", self.ms_btn)
            return
        if not s.eligible_for_pooling:
            from ...mi.capabilities import reason

            self.ms_note.refuse("mi.store.incomplete", reason("mi.store.incomplete"), self.ms_btn)
            return
        kind = self.ms_kind.currentData()
        sel = [self.ms_vars.item(i).data(Qt.UserRole) for i in range(self.ms_vars.count())
               if self.ms_vars.item(i).checkState() == Qt.Checked]
        y, cl = self.ms_outcome.currentData(), self.ms_cluster.currentData()
        design = {k: c.currentData() for k, c in self.ms_design.items()}
        if (kind in ("alpha", "efa") and len(sel) < 2) or (kind in ("icc1", "vc_oneway") and not (y and cl)) or \
                (kind == "survey" and not (y and sel)) or (kind == "score" and not (y and self.ms_scale.currentData())):
            self.ms_note.refuse("UI-MI-NO-ANALYSIS", "Choose the variables this route needs.", self.ms_btn)
            return
        self.ms_note.allow(self.ms_btn)
        ident = results.set_identity(s)
        ctx = isolation.capture(self.state)
        self.running = {"cancel": threading.Event(), "ctx": ctx, "stale": False, "what": "pool"}
        workdir = Path(self.state._workdir) / "mi_pool" / uuid.uuid4().hex[:12]
        self.pooled_view.setHtml(_p("Running the pooled route…"))
        self._sync()
        level = 0.95

        class _Spec:      # duck-typed fixed analysis for results.pooled_result (stored with the record)
            def __init__(self, rec):
                d = rec.get("spec") or {}
                self.production_key = rec.get("production_key", d.get("production_key", kind))
                self.variables = {k: list(v) for k, v in (d.get("variables") or {}).items()}
                self.options = dict(d.get("options") or {})
                self.level = float(d.get("level", 0.95))
                self._d = d

            def has_custom(self):
                return False

            def to_dict(self):
                return dict(self._d)

        scale = self.ms_scale.currentData()

        def job(session):
            frames = s.completed_all()
            if kind == "score":
                from ...core.scoring import definition

                defn = definition(ds, scale[0], scale[1])
                try:
                    from ...mi.engine import plan_from_manifest

                    IT.check_plan(plan_from_manifest(s.manifest), defn, y)
                    fr = IT.score_frames(defn, frames, y)
                    rec = RT.run(session.worker, ds, RT.MIAnalysisSpec("t_one_sample", {"dependent": [y]}),
                                 fr, ident, workdir=workdir)
                    rec.setdefault("notes", []).append(f"Score {y} computed by {defn.name} v{defn.version} in every "
                                                       "completed dataset from its imputed items (I02).")
                except Exception as e:  # noqa: BLE001 - typed refusals are shown as records
                    rid = getattr(e, "capability_id", "i02.score.definition")
                    rec = {"schema": RT.RESULT_SCHEMA_V11, "status": "refused", "capability_id": rid, "reason": rid,
                           "message": str(e), "m": s.m, "spec": {"production_key": "mi_score"}}
            elif kind in ("alpha", "icc1", "vc_oneway"):
                rec = T.run(ds, kind, frames, ident, items=sel, outcome=y or "", cluster=cl or "", level=level)
            elif kind == "efa":
                rec = FM.run(session.worker, ds, sel, int(self.ms_factors.value()), frames, ident,
                             inference=self.ms_inference.isChecked(), workdir=workdir)
            else:
                rec = SM.run(session.worker, ds, design, y, [x for x in sel if x != y], frames, ident,
                             set_plan=s.manifest["plan"] | {"variables": [v_["name"] for v_ in s.variables]},
                             workdir=workdir)
            sp = _Spec(rec)
            edu = None
            if kind == "alpha":                     # concise code: alpha pooled on ln(1 - alpha) (I05)
                from ...mi import edu_binding, engine

                edu = edu_binding.edu_values(engine.plan_from_manifest(s.manifest), s, sp, ds, rec)
            return results.pooled_result(rec, s, sp, ds, edu)

        self.state.run_r(job, isolation.bound(self.state, ctx, self._pooled_done, self._stale_done),
                         isolation.bound(self.state, ctx, self._pooled_failed, self._stale_done))

    def _fill_mixed_form(self) -> None:
        s = self._pool_set_obj()
        keep_o, keep_g = self.mx_outcome.currentData(), self.mx_group.currentData()
        checked = {self.mx_preds.item(i).data(Qt.UserRole) for i in range(self.mx_preds.count())
                   if self.mx_preds.item(i).checkState() == Qt.Checked}
        self.mx_outcome.clear()
        self.mx_preds.clear()
        self.mx_group.clear()
        ds = self._ds()
        if s is None or ds is None:
            return
        clusters = {t.get("cluster") for t in s.manifest["plan"]["targets"] if t.get("cluster")}
        for v in s.variables:
            n = v["name"]
            label = ds.var(n).display_name if n in ds.variables else n
            if n in clusters:
                self.mx_group.addItem(label, n)
                continue
            self.mx_outcome.addItem(label, n)
            it = QListWidgetItem(label)
            it.setData(Qt.UserRole, n)
            it.setFlags(it.flags() | Qt.ItemIsUserCheckable)
            it.setCheckState(Qt.Checked if n in checked else Qt.Unchecked)
            self.mx_preds.addItem(it)
        for w, keep in ((self.mx_outcome, keep_o), (self.mx_group, keep_g)):
            i = w.findData(keep) if keep is not None else -1
            if i >= 0:
                w.setCurrentIndex(i)

    def mixed_spec(self):
        """(MixedPoolSpec, set) from the form, or (None, reason)."""
        from ...analysis.model_builder import guided
        from ...mi.pooled_mixed import MixedPoolSpec

        s = self._pool_set_obj()
        y, g = self.mx_outcome.currentData(), self.mx_group.currentData()
        preds = [self.mx_preds.item(i).data(Qt.UserRole) for i in range(self.mx_preds.count())
                 if self.mx_preds.item(i).checkState() == Qt.Checked and self.mx_preds.item(i).data(Qt.UserRole) != y]
        if s is None or not y or not g:
            return None, "Choose a two-level imputation set, an outcome and its grouping factor."
        slopes = [x.strip() for x in self.mx_slopes.text().split(",") if x.strip()]
        fam = self.mx_family.currentData()
        opts = dict(family=fam, method=self.mx_method.currentData() if fam == "gaussian" else "ML", inference="z")
        if fam != "gaussian":
            opts["approximation"] = "laplace"
        m = guided(y, predictors=preds, groups=[{"group": [g], "slopes": slopes}], **opts)
        return MixedPoolSpec(m, 0.95), s

    def run_pooled_mixed(self) -> None:
        from ...mi import pooled_mixed as PM, results

        if self.running is not None:
            return
        fam = self.mx_family.currentData()
        if fam in PM.REFUSED_MODELS:            # OWN-160-17: refused before any set check or fit
            from ...core.refusals import lookup

            rid, detail = PM.REFUSED_MODELS[fam]
            lk = lookup(rid)
            self.mx_note.refuse(rid, f"{lk.reason}: {detail}. Supported alternative: {lk.alternative}", self.mx_btn)
            return
        spec, s = self.mixed_spec()
        if spec is None:
            self.mx_note.refuse("UI-MI-NO-ANALYSIS", s, self.mx_btn)
            return
        if not s.eligible_for_pooling:
            from ...mi.capabilities import reason

            self.mx_note.refuse("mi.store.incomplete", reason("mi.store.incomplete"), self.mx_btn)
            return
        bad = PM.validate(self._ds(), spec.model, s.manifest["plan"])
        if bad:
            from ...core.refusals import lookup

            self.mx_note.refuse(bad[0], f"{lookup(bad[0]).reason}: {bad[1]}", self.mx_btn)
            return
        self.mx_note.allow(self.mx_btn)
        self._start_mixed(spec, s)

    def _start_mixed(self, spec, s) -> None:
        from ...mi import pooled_mixed as PM, results

        ds = self._ds()
        ctx = isolation.capture(self.state)
        self.running = {"cancel": threading.Event(), "ctx": ctx, "stale": False, "what": "pool"}
        workdir = Path(self.state._workdir) / "mi_pool" / uuid.uuid4().hex[:12]
        self.pooled_view.setHtml(_p("Running the pooled mixed model…"))
        self._sync()

        def job(session):
            rec = PM.run(session.worker, ds, spec.model, s.completed_all(), results.set_identity(s),
                         set_plan=s.manifest["plan"], level=spec.level, contrast_specs=spec.contrast_specs,
                         joint_specs=spec.joint_specs, contrast_adjust=spec.contrast_adjust, workdir=workdir)
            from ...mi import edu_binding, engine

            edu = edu_binding.edu_values(engine.plan_from_manifest(s.manifest), s, spec, ds, rec)
            return results.pooled_result(rec, s, spec, ds, edu)

        self.state.run_r(job, isolation.bound(self.state, ctx, self._pooled_done, self._stale_done),
                         isolation.bound(self.state, ctx, self._pooled_failed, self._stale_done))

    def _build_sensitivity(self) -> None:
        v = self._scroll_tab("Sensitivity")
        v.addWidget(QLabel("Uses the analysis of the Pooled Analyses tab and the selected imputation set."))
        row = QHBoxLayout()
        self.cc_btn = _button("Complete-case comparator")
        self.cc_btn.clicked.connect(self.run_complete_case)
        row.addWidget(self.cc_btn)
        self.alt_set = QComboBox()
        self.alt_set.setAccessibleName("Alternative imputation set")
        row.addWidget(QLabel("Alternative plan (set):"))
        row.addWidget(self.alt_set)
        self.alt_btn = _button("Compare with alternative plan")
        self.alt_btn.clicked.connect(self.run_alternative)
        row.addWidget(self.alt_btn)
        row.addWidget(self._learn("mi.MI11"))
        row.addStretch(1)
        v.addLayout(row)
        self.sens_note = RefusalNote("Sensitivity analysis")
        v.addWidget(self.sens_note)
        box = QGroupBox("MNAR delta adjustment (prespecify the grid BEFORE any result)")
        f = QFormLayout(box)
        self.delta_target = QComboBox()
        self.delta_target.setAccessibleName("Delta target")
        f.addRow("Target", self.delta_target)
        self.delta_grid = QLineEdit("-1, -0.5, 0, 0.5, 1")
        self.delta_grid.setAccessibleName("Delta grid")
        f.addRow("Delta grid", self.delta_grid)
        self.delta_term = QComboBox()
        self.delta_term.setAccessibleName("Estimand term for the tipping table")
        f.addRow("Estimand term", self.delta_term)
        self.delta_term.currentIndexChanged.connect(lambda *_: self._sync_sensitivity())
        self.delta_rationale = QLineEdit()
        self.delta_rationale.setAccessibleName("Rationale of the delta range")
        self.delta_rationale.setPlaceholderText("why this range is plausible (investigator assumption)")
        f.addRow("Rationale", self.delta_rationale)
        lr = QHBoxLayout()
        self.lock_btn = _button("Lock scenario set")
        self.lock_btn.clicked.connect(self.lock_scenarios)
        self.delta_btn = _button("Run delta scenarios")
        self.delta_btn.clicked.connect(self.run_delta)
        lr.addWidget(self.lock_btn)
        lr.addWidget(self.delta_btn)
        lr.addStretch(1)
        f.addRow(lr)
        self.delta_note = RefusalNote("Delta adjustment")
        f.addRow(self.delta_note)
        v.addWidget(box)
        self.refused_mnar = QLabel(
            "Unavailable: ordinal or nominal MNAR targets (no verified delta method) [mi.mnar.unsupported_type]\n"
            "Unavailable: multilevel / repeated-measures MNAR [mi.mnar.multilevel]\n"
            "Unavailable: delta adjustment with bounds [mi.mnar.constraint]")
        self.refused_mnar.setWordWrap(True)
        self.refused_mnar.setFocusPolicy(Qt.TabFocus)
        self.refused_mnar.setAccessibleName("Refused sensitivity types")
        v.addWidget(self.refused_mnar)
        self.sens_view = _browser("Sensitivity result")
        self.sens_view.setMinimumHeight(300)
        v.addWidget(self.sens_view, 1)

    def _build_code(self) -> None:
        v = self._scroll_tab("Code & Audit")
        v.addWidget(QLabel("Exact reproduction code (plan, set, pooled analysis): full reproducibility."))
        self.code_kind = QComboBox()
        self.code_kind.setAccessibleName("Exact code shown")
        for label, key in (("Confirmed plan (JSON, plan id)", "plan"), ("Imputation set: exact R code", "set"),
                           ("Pooled analysis: exact R code", "pooled"), ("Set manifest (JSON)", "manifest")):
            self.code_kind.addItem(label, key)
        self.code_kind.currentIndexChanged.connect(lambda _i: self._show_code())
        v.addWidget(self.code_kind)
        self.code_view = QPlainTextEdit()
        self.code_view.setReadOnly(True)
        self.code_view.setLineWrapMode(QPlainTextEdit.NoWrap)
        self.code_view.setAccessibleName("Exact reproduction code")
        self.code_view.setMinimumHeight(240)
        v.addWidget(self.code_view, 1)
        self.code_note = RefusalNote("Exact code")
        v.addWidget(self.code_note)
        v.addWidget(QLabel("Educational code for the shown pooled result (Your analysis in R):"))
        self.edu_host = QVBoxLayout()
        v.addLayout(self.edu_host)
        self.edu_panel = None
        self.edu_note = RefusalNote("Educational MI code")
        v.addWidget(self.edu_note)

    # ===================================================================================================== state
    def _ds(self):
        return self.state.dataset

    def _project_changed(self) -> None:
        """EXT-A7-03: a project switch withdraws every output, cancels a running job (its completion is dropped) and
        resets every refusal."""
        if self.running is not None:
            self.running["cancel"].set()
            self.running["stale"] = True
        self.view = self.view_ctx = self.rec = self.plan = self.hard = None
        self.flags, self.confirmed_id = [], None
        self.current_set = self.current_result = self.sens_result = self.sens_plan = self.mcar_result = None
        for w in (self.overview_view, self.patterns_view, self.mcar_view, self.plan_view, self.diag_view,
                  self.set_info, self.pooled_view, self.sens_view):
            w.clear()
        for w in (self.map_alt, self.diag_alt, self.code_view):
            w.clear()
        self.map_canvas.set_payload(None)
        self.diag_canvas.set_payload(None)
        self.inspect_view.setRowCount(0)
        self.inspect_view.setColumnCount(0)
        self.con_editor.clear()
        self.inspect_consent.setChecked(False)
        self.export_consent.setChecked(False)
        self.export_original.setChecked(False)
        self.delete_confirm.setChecked(False)
        for n in self.findChildren(RefusalNote):
            n.reset()
        ds = self._ds()
        self.var_select.set_variables(ds, ds.names() if ds is not None else [], keep=False)
        if ds is not None:
            self.var_select.set_selected(ds.names())
        self.title.setText(SECTION if ds is None else f"{SECTION}: {ds.source.path}")
        if self.stale_note:
            self.status.setText(self.stale_note)
            self.stale_note = ""
        else:
            self.status.setText("")
        self._fill_view_lists()
        self._refresh_sets()
        self._refresh_history()
        self._show_edu()
        self._sync()

    def _data_changed(self) -> None:
        """A data / metadata change of the open project makes the frozen view stale (never silently re-frozen)."""
        if self.view is not None and self._ds() is not None and not self.view.is_current(self._ds()):
            self.status.setText("The data changed after the view was frozen: freeze the view again "
                                "[mi.view.stale]. Stored imputation sets and results are unchanged.")
        self._sync()

    def _view_current(self) -> bool:
        ds = self._ds()
        return self.view is not None and ds is not None and self.view.is_current(ds)

    def _sync(self) -> None:
        """Enable / disable every action and state the reason of each disabled one (visible id)."""
        ds = self._ds()
        busy = self.running is not None
        n = self.freeze_note
        if ds is None:
            self.freeze_btn.setEnabled(False)
            n.refuse("UI-MI-NO-DATA", "Open or import a dataset first.", self.freeze_btn)
        elif busy:
            self.freeze_btn.setEnabled(False)
            n.refuse("UI-MI-RUNNING", "An imputation run is in progress (cancel it or wait).", self.freeze_btn)
        else:
            self.freeze_btn.setEnabled(True)
            n.allow(self.freeze_btn)
        # MCAR
        if not self._view_current():
            self._refuse_view(self.mcar_note, self.mcar_btn)
        else:
            self.mcar_btn.setEnabled(True)
            self.mcar_note.allow(self.mcar_btn)
        # plan
        if not self._view_current():
            self._refuse_view(self.recommend_note, self.recommend_btn)
        elif busy:
            self.recommend_btn.setEnabled(False)
            self.recommend_note.refuse("UI-MI-RUNNING", "An imputation run is in progress.", self.recommend_btn)
        else:
            self.recommend_btn.setEnabled(True)
            self.recommend_note.allow(self.recommend_btn)
        self._sync_plan()
        # run
        self.cancel_btn.setEnabled(busy)
        if busy:
            self.cancel_note.allow(self.cancel_btn)
        else:
            self.cancel_note.refuse("UI-MI-NO-RESULT", "No run is in progress.", self.cancel_btn)
        if busy:
            self.run_btn.setEnabled(False)
            self.run_note.refuse("UI-MI-RUNNING", "A run is in progress.", self.run_btn)
        elif self.plan is None:
            self.run_btn.setEnabled(False)
            self.run_note.refuse("UI-MI-NO-PLAN", "Recommend and confirm a plan in the Imputation Plan tab.",
                                 self.run_btn)
        elif not self._view_current():
            self._refuse_view(self.run_note, self.run_btn)
        elif self.confirmed_id != self.plan.plan_id:
            self.run_btn.setEnabled(False)
            self.run_note.refuse("UI-MI-UNCONFIRMED", "The plan shown is not confirmed: review it and press "
                                 "'Confirm this plan' (OD11).", self.run_btn)
        else:
            self.run_btn.setEnabled(True)
            self.run_note.allow(self.run_btn)
        # review
        s = self.current_set
        need_review = s is not None and s.status == "needs_review"
        self.review_btn.setEnabled(need_review and not busy)
        if need_review:
            self.review_note.allow(self.review_btn)
        else:
            self.review_note.refuse("UI-MI-NO-SET", "No imputation set with logged events awaiting review is shown.",
                                    self.review_btn)
        self._sync_sets()
        self._sync_pooled()
        self._sync_contrasts()
        self._sync_sensitivity()

    def _refuse_view(self, note: RefusalNote, btn: QPushButton) -> None:
        btn.setEnabled(False)
        if self._ds() is None:
            note.refuse("UI-MI-NO-DATA", "Open or import a dataset first.", btn)
        elif self.view is None:
            note.refuse("UI-MI-NO-VIEW", "Freeze the analysis view in the Overview tab first.", btn)
        else:
            from ...mi.capabilities import reason

            note.refuse("mi.view.stale", reason("mi.view.stale"), btn)

    # ===================================================================================================== overview
    def freeze(self) -> None:
        from ...mi import missingness as M
        from ...mi.capabilities import MIRefusal

        ds = self._ds()
        if ds is None or self.running is not None:
            return
        names = self.var_select.selected()
        try:
            spec = M.MissingSpec.make(declared=parse_codes(self.declared_edit.text(), ds),
                                      rules=parse_rules(self.rules_edit.text(), ds))
            view = M.freeze_view(ds, names, spec)
        except MIRefusal as e:
            self.freeze_note.refuse(e.capability_id, f"{e.reason} {e.detail}".strip(), key="freeze_error")
            return
        except ValueError as e:
            self.freeze_note.refuse("mi.view.invalid_rule", str(e), key="freeze_error")
            return
        self.freeze_note.allow(key="freeze_error")
        self.view, self.view_ctx = view, isolation.capture(self.state)
        self.rec = self.plan = None
        self.flags, self.confirmed_id = [], None
        self.plan_view.clear()
        self._render_overview()
        self._fill_view_lists()
        warn = M.code_type_warnings(ds, spec)      # SX151-FIX2-AF6: a code that cannot match is shown, never silent
        shown = warn[:WARN_CAP]
        more = (f" (and {len(warn) - WARN_CAP} more code warning(s); check the declared codes)"
                if len(warn) > WARN_CAP else "")
        self.status.setText(f"View frozen: {view.n_rows} rows, {len(view.names)} variables (view {view.view_hash[:12]})."
                            + "".join(f" Warning: {w}" for w in shown) + more)
        self._sync()

    def _render_overview(self) -> None:
        from ...mi import missingness as M

        v = self.view
        ov = M.overview(v).to_dict()
        parts = [_p(MECHANISM_NOTE, bold=True)]
        rows = [[r["display_name"], _f(r["n"], "count"), _f(r["observed"], "count"), _f(r["blank"], "count"),
                 _f(r["declared"], "count"), _f(r["invalid"], "count"), _f(r["structural"], "count"),
                 _f(r["eligible"], "count"), _f(r["missing_eligible"], "count"),
                 _f(r["pct_missing_of_eligible"], "percent"), _f(r["pct_missing_of_all"], "percent")]
                for r in ov["variables"]]
        parts.append(_table(["variable", "n (all rows)", "observed", "blank", "declared", "invalid", "structural",
                             "eligible", "missing (eligible)", "% of eligible", "% of all rows"], rows,
                            "Missing values per variable (both denominators)"))
        rw = ov["rows"]
        parts.append(_table(["rows", "complete", "with any missing", "all missing", "structural cells"],
                            [[_f(rw["n_rows"], "count"), _f(rw["rows_complete"], "count"),
                              _f(rw["rows_any_missing"], "count"), _f(rw["rows_all_missing"], "count"),
                              _f(rw["structural_cells"], "count")]], "Rows (" + rw["denominator"] + ")"))
        dist = rw["per_row_missing_distribution"]
        parts.append(_table(["missing cells per row", "rows"], [[k, _f(c, "count")] for k, c in dist.items()]))
        fl = ov["flow"]
        parts.append(_table(["step", "excluded", "remaining"], [[s["step"], _f(s["excluded"], "count"),
                                                                 _f(s["remaining"], "count")] for s in fl["steps"]],
                            "Sample flow of the frozen view (" + fl["order"] + ")"))
        gc = M.group_comparisons(v)
        if len(gc):
            rows = []
            for r in gc.itertuples(index=False):
                lv = "" if (r.level is None or (isinstance(r.level, float) and math.isnan(r.level))) else str(r.level)
                rows.append([r.indicator, r.variable, lv, r.kind, _f(r.n_missing_group, "count"),
                             _f(r.n_observed_group, "count"), _f(r.estimate_missing_group),
                             _f(r.estimate_observed_group), _f(r.difference),
                             f"[{_f(r.ci_low)}, {_f(r.ci_high)}]", numfmt.fmt_p(r.p), numfmt.fmt_p(r.p_holm), r.note])
            parts.append(_table(["missing in", "compared variable", "level", "summary", "n missing group",
                                 "n observed group", "missing group", "observed group", "difference",
                                 f"{numfmt.fmt_level(float(gc['conf'].iloc[0]))} CI", "p", "p (Holm)", "test"], rows,
                                f"Observed versus missing groups ({int(gc.attrs.get('n_comparisons', len(gc)))} "
                                "comparisons; Holm adjustment over all of them; exploratory)"))
            parts.append(_p(str(gc.attrs.get("caveat", ""))))
        parts.append(_p(ov["caveat"]))
        self.overview_view.setHtml("".join(parts))
        # patterns
        pat = ov["patterns"]
        names = [x.display_name for x in v.variables]
        prow = [[p["pattern"], _f(p["rows"], "count"), _f(p["pct_of_rows"], "percent"),
                 _f(p["n_missing_variables"], "count"), _f(p["n_structural"], "count")] for p in pat]
        com = ov["comissingness"]
        crow = [[names[i]] + [_f(c, "count") for c in row] for i, row in enumerate(com["counts"])]
        self.patterns_view.setHtml(
            _p(MECHANISM_NOTE, bold=True)
            + _p("Pattern code per variable in view order (" + ", ".join(names) + "): 0 = observed, 1 = missing, "
                 "S = structural.")
            + _table(["pattern", "rows", "% of rows", "missing variables", "structural"], prow, "Patterns")
            + _table(["variable"] + names, crow, "Co-missingness (rows missing both)"))
        hm = M.heatmap_payload(v)
        self.map_canvas.set_payload(hm)
        self.map_alt.setPlainText(self.map_canvas.alt_text())

    def _fill_view_lists(self) -> None:
        """Lists that depend on the frozen view: MCAR variables, targets, auxiliaries, outcome."""
        from ...mi.missingness import CellState

        for w in (self.mcar_vars, self.target_list, self.aux_list):
            w.clear()
        self.outcome.clear()
        self.outcome.addItem("(none)", None)
        self.cluster_combo.clear()
        self.cluster_combo.addItem("none (single-level chained equations)", None)
        v = self.view
        if v is None:
            return
        from ...mi.multilevel import cluster_vars

        for c in cluster_vars(v):
            self.cluster_combo.addItem(v.var(c).display_name, c)
        for x in v.variables:
            miss = int(v.missing_mask(x.name).sum())
            if x.measure == "continuous":
                it = QListWidgetItem(x.display_name)
                it.setData(Qt.UserRole, x.name)
                it.setFlags(it.flags() | Qt.ItemIsUserCheckable)
                it.setCheckState(Qt.Checked)
                self.mcar_vars.addItem(it)
            t = QListWidgetItem(f"{x.display_name}  ({miss} missing)")
            t.setData(Qt.UserRole, x.name)
            t.setFlags(t.flags() | Qt.ItemIsUserCheckable)
            t.setCheckState(Qt.Checked if miss and not x.is_key and not (v.state(x.name) == CellState.STRUCTURAL).all()
                            else Qt.Unchecked)
            self.target_list.addItem(t)
            a = QListWidgetItem(x.display_name)
            a.setData(Qt.UserRole, x.name)
            a.setFlags(a.flags() | Qt.ItemIsUserCheckable)
            a.setCheckState(Qt.Checked if not miss and not x.is_key else Qt.Unchecked)
            self.aux_list.addItem(a)
            self.outcome.addItem(x.display_name, x.name)

    @staticmethod
    def _checked(w: QListWidget) -> list[str]:
        return [w.item(i).data(Qt.UserRole) for i in range(w.count()) if w.item(i).checkState() == Qt.Checked]

    @staticmethod
    def _set_checked(w: QListWidget, names: list[str]) -> None:
        for i in range(w.count()):
            w.item(i).setCheckState(Qt.Checked if w.item(i).data(Qt.UserRole) in names else Qt.Unchecked)

    # ===================================================================================================== MCAR
    def run_mcar(self) -> None:
        from ...mi import mcar

        if not self._view_current():
            self._sync()
            return
        names = self._checked(self.mcar_vars)
        r = mcar.little_mcar(self.view, names)
        self.mcar_result = r
        d = r.to_dict()
        self.mcar_note.allow(key="result")
        parts = [_p(MCAR_NOTE, bold=True), _p(MECHANISM_NOTE)]
        if r.status != "ok":
            self.mcar_note.refuse(r.capability_id, r.reason, key="result", prefix="Refused")
            parts.append(_p(f"Refused [{r.capability_id}]: {r.reason}"))
        else:
            parts.append(_table(["statistic (d²)", "df", "p", "patterns", "rows used", "rows all missing (excluded)",
                                 "EM iterations", "converged"],
                                [[_f(r.statistic, "stat"), _f(r.df, "df"), numfmt.fmt_p(r.p_value, log10_p=r.log10_p),
                                  _f(r.n_patterns, "count"), _f(r.n_used, "count"),
                                  _f(r.n_all_missing_excluded, "count"), _f(d["em"]["iterations"], "count"),
                                  "yes" if d["em"]["converged"] else "no"]],
                                "Little's MCAR test: " + ", ".join(r.variables)))
            parts.append(_table(["pattern", "rows", "observed variables"],
                                [[p["pattern"], _f(p["rows"], "count"), _f(p["observed_variables"], "count")]
                                 for p in r.patterns], "Patterns used"))
            parts.append(_p("Convention: " + r.convention))
        parts.append(_p(r.caveat))
        self.mcar_view.setHtml("".join(parts))

    # ===================================================================================================== plan
    def recommend(self) -> None:
        from ...mi import plan as PL
        from ...mi.capabilities import MIRefusal
        from ...mi.defaults import ResourceLimits

        if not self._view_current() or self.running is not None:
            self._sync()
            return
        self.limits = ResourceLimits(max_m=int(self.max_m.value()))
        targets = self._checked(self.target_list)
        aux = [a for a in self._checked(self.aux_list) if a not in targets]
        self.recommend_note.allow(key="error")
        try:
            passives = {}
            for part in [p for p in self.passive_edit.text().split(";") if p.strip()]:
                if "=" not in part:
                    raise ValueError(f"{part.strip()!r}: write name = expression")
                k, e = part.split("=", 1)
                passives[k.strip()] = parse_expr(e.strip(), self.view.names)
            kw = dict(auxiliaries=aux, passives=passives, outcome=self.outcome.currentData(),
                      seed=int(self.seed.value()), limits=self.limits, maxit=int(self.maxit.value()),
                      donors=int(self.donors.value()))
            cluster = self.cluster_combo.currentData()
            if cluster:                                 # v1.6.0 I03: two-level recommendation
                from ...mi import multilevel as ML

                level2 = [x.strip() for x in self.level2_edit.text().split(",") if x.strip()]
                slopes: dict[str, list[str]] = {}
                for part in [p for p in self.slopes_edit.text().split(";") if p.strip()]:
                    if ":" not in part:
                        raise ValueError(f"{part.strip()!r}: write target: slope variable(s)")
                    k, vs = part.split(":", 1)
                    slopes[k.strip()] = [x.strip() for x in vs.split(",") if x.strip()]
                rec = ML.recommend(self.view, [t for t in targets if t != cluster], cluster,
                                   purpose=self.purpose.currentData(), level2=level2, random_slopes=slopes, **kw)
            else:
                rec = PL.recommend(self.view, targets, self.purpose.currentData(), **kw)
        except MIRefusal as e:
            self.recommend_note.refuse(e.capability_id, f"{e.reason} {e.detail}".strip(), key="error")
            return
        except ValueError as e:
            self.recommend_note.refuse("mi.plan.passive_invalid", str(e), key="error")
            return
        self.rec = rec
        self._set_plan(rec.plan)

    def _set_plan(self, plan) -> None:
        """Show `plan` (assessed) in the editors; the confirmation is withdrawn unless it is the confirmed plan."""
        from ...mi import plan as PL
        from ...mi.capabilities import MIRefusal

        self.plan = plan
        try:
            self.flags = PL.assess(plan, self.view, self.limits)
            hard = None
        except MIRefusal as e:
            self.flags, hard = [], e
        self.guidance = None
        if hard is None:            # v1.6.0 I01: PMM guidance (rationale only: the plan identity is unchanged)
            from ...mi import pmm_guidance as PG

            self.recommend_note.allow(key="terms")
            try:
                self.plan, self.guidance = PG.with_guidance(plan, self.view, self._substantive_terms())
            except ValueError as e:
                self.guidance = None
                self.recommend_note.refuse("mi.view.unknown_variable", f"Analysis terms: {e} (no PMM guidance "
                                           "computed)", key="terms")
            except (MIRefusal, KeyError):
                self.guidance = None
        self.hard = hard
        self._fill_plan_editors(plan)
        self._render_plan(hard)
        self._sync()

    def _fill_plan_editors(self, plan) -> None:
        from ...mi.plan import METHODS

        for w, val in ((self.m_spin, plan.m), (self.plan_maxit, plan.maxit), (self.plan_seed, plan.seed)):
            w.blockSignals(True)
            w.setValue(int(val))
            w.blockSignals(False)
        self.target_table.setRowCount(len(plan.targets))
        for i, t in enumerate(plan.targets):
            it = QTableWidgetItem(self.view.var(t.name).display_name)
            it.setData(Qt.UserRole, t.name)
            it.setFlags(it.flags() & ~Qt.ItemIsEditable)
            self.target_table.setItem(i, 0, it)
            combo = QComboBox()
            meas = self.view.var(t.name).measure
            two_level = any(x.cluster is not None for x in plan.targets)
            for m, d in METHODS.items():
                if meas in d["measures"] and (("level" in d) == two_level):
                    combo.addItem(f"{m} ({d['label']})", m)
            if combo.findData(t.method) < 0:
                combo.addItem(t.method, t.method)
            combo.setCurrentIndex(combo.findData(t.method))
            combo.setAccessibleName(f"Method for {t.name}")
            self.target_table.setCellWidget(i, 1, combo)
            dn = QSpinBox()
            dn.setRange(0, 50)
            dn.setSpecialValueText("-")
            dn.setValue(int(t.donors or 0))
            dn.setAccessibleName(f"Donors for {t.name}")
            self.target_table.setCellWidget(i, 2, dn)
            for col, b in ((3, t.lower), (4, t.upper)):
                e = QLineEdit("" if b is None else repr(float(b)))
                e.setAccessibleName(f"{'Lower' if col == 3 else 'Upper'} bound for {t.name}")
                self.target_table.setCellWidget(i, col, e)
        names = list(plan.variables)
        self.pred_table.clear()
        self.pred_table.setRowCount(len(plan.targets))
        self.pred_table.setColumnCount(len(names))
        self.pred_table.setHorizontalHeaderLabels([self.view.var(n).display_name for n in names])
        self.pred_table.setVerticalHeaderLabels([self.view.var(t.name).display_name for t in plan.targets])
        for i, t in enumerate(plan.targets):
            for j, n in enumerate(names):
                it = QTableWidgetItem("")
                it.setData(Qt.UserRole, n)
                if n == t.name:
                    it.setFlags(Qt.NoItemFlags)
                else:
                    it.setFlags(Qt.ItemIsUserCheckable | Qt.ItemIsEnabled | Qt.ItemIsSelectable)
                    it.setCheckState(Qt.Checked if n in t.predictors else Qt.Unchecked)
                self.pred_table.setItem(i, j, it)

    def _move_target(self, d: int) -> None:
        """Visit order: move the selected target earlier / later (applied with 'Apply changes')."""
        r = self.target_table.currentRow()
        if self.plan is None or r < 0 or not 0 <= r + d < self.target_table.rowCount():
            return
        ts = list(self._edited_targets())
        ts[r], ts[r + d] = ts[r + d], ts[r]
        self._set_plan(self.plan.with_changes(targets=tuple(ts)))
        self.target_table.setCurrentCell(r + d, 0)

    def _edited_targets(self):
        from ...mi.plan import TargetSpec

        out = []
        names = list(self.plan.variables)
        for i in range(self.target_table.rowCount()):
            name = self.target_table.item(i, 0).data(Qt.UserRole)
            method = self.target_table.cellWidget(i, 1).currentData()
            donors = int(self.target_table.cellWidget(i, 2).value()) or None
            bounds = []
            for col in (3, 4):
                t = self.target_table.cellWidget(i, col).text().strip()
                bounds.append(float(t) if t else None)
            preds = tuple(n for j, n in enumerate(names)
                          if self.pred_table.item(i, j) is not None and n != name
                          and self.pred_table.item(i, j).checkState() == Qt.Checked)
            if method == "pmm" and donors is None:      # switching back to PMM: the plan's donor default, shown
                donors = int(self.donors.value())
            old_t = next((t for t in self.plan.targets if t.name == name), None)
            cl = old_t.cluster if old_t is not None else None
            rnd = tuple(r for r in (old_t.random if old_t is not None else ()) if r in preds)
            out.append(TargetSpec(name, method, preds, donors if method == "pmm" else None, bounds[0], bounds[1],
                                  cl, rnd))
        return out

    def apply_changes(self) -> None:
        """The user's edits become the plan shown (assessed again); confirmation is withdrawn (OD11)."""
        from ...mi.capabilities import MIRefusal

        if self.plan is None:
            return
        self.plan_note.allow(key="edit")
        try:
            targets = tuple(self._edited_targets())
        except ValueError as e:
            self.plan_note.refuse("mi.plan.constraint_impossible", f"bound is not a number ({e})", key="edit")
            return
        m = int(self.m_spin.value())
        if m == 1:            # never pooled MI; shown with its id, the plan keeps its previous m
            from ...mi.capabilities import reason

            self.plan_note.refuse("mi.plan.m_one", reason("mi.plan.m_one"), key="edit")
            self.confirmed_id = None
            self._sync()
            return
        try:
            p = self.plan.with_changes(targets=targets, maxit=int(self.plan_maxit.value()),
                                       seed=int(self.plan_seed.value()))
            rec_m = self.rec.plan.m if self.rec is not None else None
            p = p.with_m(m, recommended=rec_m)
        except MIRefusal as e:
            self.plan_note.refuse(e.capability_id, f"{e.reason} {e.detail}".strip(), key="edit")
            return
        self._set_plan(p)

    def _render_plan(self, hard=None) -> None:
        from ...mi import plan as PL

        p = self.plan
        d = p.describe()
        parts = []
        if self.confirmed_id == p.plan_id:
            parts.append(_p(f"Confirmed plan {p.plan_id[:12]}.", bold=True))
        else:
            parts.append(_p("Not confirmed: review the exact plan, the estimate and the flags, then confirm.", bold=True))
        if hard is not None:
            parts.append(_p(f"Refused [{hard.capability_id}]: {hard.reason} {hard.detail}"))
        est = PL.estimate(p, self.view)
        parts.append(_table(["engine", "m", "maxit", "seed", "RNG", "purpose", "outcome", "visit sequence"],
                            [[d["engine"], _f(d["m"], "count"), _f(d["maxit"], "count"), str(d["seed"]),
                              ", ".join(d["rng"]), d["purpose"], d["outcome"] or "-", " > ".join(d["visit_sequence"])]],
                            f"Exact plan {d['plan_id']}"))
        parts.append(_table(["target", "method", "predictors", "donors", "bounds"],
                            [[t["variable"], t["method"], ", ".join(t["predictors"]) or "(none)",
                              "-" if t["donors"] is None else str(t["donors"]),
                              "-" if t["bounds"] == [None, None] else f"[{_f(t['bounds'][0])}, {_f(t['bounds'][1])}]"]
                             for t in d["targets"]], "Imputation models"))
        if d["passive"]:
            parts.append(_table(["passive variable", "expression"], [[x["variable"], x["expression"]]
                                                                     for x in d["passive"]]))
        parts.append(_p("Estimand context: " + d["note"]))
        parts.append(_table(["imputed cells per imputation", "total imputed cells", "archive size (estimate)",
                             "time (estimate)"],
                            [[_f(est["imputed_cells_per_imputation"], "count"), _f(est["imputed_cells_total"], "count"),
                              _f(est["estimated_archive_bytes"], "count") + " bytes",
                              _f(est["estimated_seconds"]) + " s"]], "Size and time estimate (before running)"))
        parts.append(_p(est["basis"]))
        if self.rec is not None:
            mr = self.rec.m_rule
            parts.append(_p(f"Adaptive m rule: {mr['rule']} = {mr['m_recommended']} ({mr['note']})"))
        if self.flags:
            parts.append(_table(["severity", "id", "variable", "reason"],
                                [[f.severity, f.capability_id, f.variable, f.reason] for f in self.flags],
                                "Flags (blocking flags must be resolved before a run)"))
        else:
            parts.append(_p("No flags."))
        g = self.guidance
        if g and g.get("targets"):
            rows = []
            for d in g["targets"]:
                if d.get("status") != "ok":
                    rows.append([d["target"], d.get("status", ""), "", "", "", "", d.get("note", "")])
                    continue
                rows.append([d["target"], _f(d["n_evaluable"], "count") + " / " + _f(d["n_missing"], "count"),
                             _f(d["beyond_range"], "probability"), _f(d["outer_tails"], "probability"),
                             "-" if d.get("std_mean_difference") is None else _f(d["std_mean_difference"]),
                             ", ".join(x["term"] for x in d.get("interaction_terms") or []) or "-",
                             ("tail risk; " if d.get("tail_flag") else "")
                             + ("interaction / nonlinear term" if d.get("interaction_terms") else "")])
            parts.append(_table(["PMM target", "evaluable / missing rows", "beyond observed predicted range",
                                 "outer 5 % tails (about 0.10 expected)", "standardized mean difference",
                                 "analysis terms", "risk"], rows, "PMM guidance (I01)"))
            for fl in g.get("flags") or []:
                parts.append(_p(f"Warning [{fl.capability_id}] {fl.variable}: {fl.reason}"))
            parts.append(_p(g["note"]))
        rat = list(p.rationale)
        if rat:
            parts.append(_table(["choice", "rationale"], [[k, t] for k, t in rat], "Rationale of the recommendation"))
        if p.user_overrides:
            parts.append(_table(["setting", "recommended", "chosen"], [[str(a), str(b), str(c)]
                                                                       for a, b, c in p.user_overrides],
                                "Your overrides of the recommendation"))
        self.plan_view.setHtml("".join(parts))

    def _sync_plan(self) -> None:
        busy = self.running is not None
        has = self.plan is not None and self._view_current()
        for b in (self.apply_btn, self.up_btn, self.down_btn):
            b.setEnabled(has and not busy)
        self.smaller_btn.setVisible(False)
        if self.plan is None:
            self.confirm_btn.setEnabled(False)
            self.plan_note.refuse("UI-MI-NO-PLAN", "Recommend a plan first.", self.confirm_btn)
            return
        if not self._view_current():
            self._refuse_view(self.plan_note, self.confirm_btn)
            return
        if self.hard is not None:                   # a hard refusal of the plan: nothing can be confirmed or run
            self.confirm_btn.setEnabled(False)
            self.plan_note.refuse(self.hard.capability_id, f"{self.hard.reason} {self.hard.detail}".strip(),
                                  self.confirm_btn)
            return
        blocking = [f for f in self.flags if f.severity == "blocking"]
        budget = next((f for f in blocking if f.capability_id == "mi.plan.budget_exceeded"), None)
        for k in self._flag_keys:                   # flags of an earlier assessment never outlive it
            self.plan_note.allow(key=k)
        self._flag_keys = set()
        if blocking:
            self.confirm_btn.setEnabled(False)
            self.plan_note.allow(self.confirm_btn)
            for f in blocking:
                k = ("flag", f.capability_id, f.variable)
                self.plan_note.refuse(f.capability_id, f.reason + (f" ({f.variable})" if f.variable else ""), key=k)
                self._flag_keys.add(k)
            if budget is not None:
                alt = max(2, int(self.limits.max_m))
                self.smaller_btn.setText(f"Use the smaller plan (m = {alt})…")
                self.smaller_btn.setVisible(True)
                self.smaller_btn.setEnabled(not busy)
        elif self.confirmed_id == self.plan.plan_id:
            self.confirm_btn.setEnabled(False)
            self.plan_note.refuse("UI-MI-UNCONFIRMED", "This plan is already confirmed; any change needs a new "
                                  "confirmation.", self.confirm_btn)
        else:
            self.confirm_btn.setEnabled(not busy)
            self.plan_note.allow(self.confirm_btn)

    def _substantive_terms(self) -> list[str]:
        """Declared analysis terms 'x*g; x^2' (variable names of the frozen view only)."""
        txt = self.subst_edit.text().strip() if hasattr(self, "subst_edit") else ""
        out = []
        for part in [p.strip() for p in txt.split(";") if p.strip()]:
            names = [x for x in part.replace(" ", "").replace(":", "*").replace("^2", "").split("*") if x]
            unknown = [x for x in names if self.view is None or x not in self.view.names]
            if unknown:
                raise ValueError(f"unknown variable(s) in analysis term {part!r}: {', '.join(unknown)}")
            out.append(part)
        return out

    def make_norm_alternative(self) -> None:
        """I01: a NEW plan with norm for the PMM targets (recorded overrides; unconfirmed; run as its own set)."""
        from ...mi import pmm_guidance as PG
        from ...mi.capabilities import MIRefusal

        if self.plan is None or not self._view_current():
            self.norm_note.refuse("UI-MI-PMM-NO-PLAN", "Recommend a plan with a PMM target first.", self.norm_btn)
            return
        try:
            alt = PG.norm_alternative(self.plan)
        except MIRefusal as e:
            self.norm_note.refuse(e.capability_id, f"{e.reason} {e.detail}".strip(), self.norm_btn)
            return
        self.norm_note.allow(self.norm_btn)
        self._set_plan(alt)
        self.status.setText("norm alternative plan shown (not confirmed): the PMM targets are imputed by norm in this "
                            "NEW plan. Confirm and run it as a separate set, then compare the pooled results in the "
                            "Sensitivity tab. Your original plan is unchanged in its set.")

    def use_smaller(self) -> None:
        """Budget refusal: the user explicitly chooses the smaller alternative plan (recorded as an override); it is
        shown unconfirmed like any other change."""
        if self.plan is None:
            return
        alt = max(2, int(self.limits.max_m))
        rec_m = self.rec.plan.m if self.rec is not None else self.plan.m
        self._set_plan(self.plan.with_m(alt, recommended=rec_m))
        self.status.setText(f"Smaller plan chosen explicitly: m = {alt} instead of the recommended {rec_m} "
                            "(recorded as your override). Confirm it before running.")

    def confirm(self) -> None:
        if self.plan is None or self.hard is not None or not self._view_current() or \
                any(f.severity == "blocking" for f in self.flags):
            self._sync()
            return
        self.confirmed_id = self.plan.plan_id
        self._render_plan()
        self.status.setText(f"Plan {self.plan.plan_id[:12]} confirmed (m = {self.plan.m}). Run it in the Run & "
                            "Diagnostics tab.")
        self._sync()

    # ===================================================================================================== run
    def run_imputation(self, *, extend_from=None, add: int = 0) -> None:
        from ...mi import engine
        from ...rbridge.locate import find_rscript

        ds = self._ds()
        if self.running is not None or ds is None:
            return
        if extend_from is None and (self.plan is None or self.confirmed_id != self.plan.plan_id
                                    or not self._view_current()):
            self._sync()
            return
        plan, view = self.plan, self.view
        ctx = isolation.capture(self.state)
        cancel = threading.Event()
        self.running = {"cancel": cancel, "ctx": ctx, "stale": False, "what": "run"}
        workdir = Path(self.state._workdir) / "mi" / uuid.uuid4().hex[:12]
        rscript = str(find_rscript(self.state.rscript_setting() or None) or "") or None
        opts = engine.RunOptions(rscript=rscript, limits=self.limits)
        sig = self.signals
        total = add if extend_from is not None else plan.m
        self.progress.setRange(0, total)
        self.progress.setValue(0)
        self.run_status.setText(f"Running {total} imputation chain(s)…")
        self._sync()

        def is_current() -> bool:
            return isolation.live(self.state, ctx) and not self.running_stale(cancel)

        def job():
            kw = dict(ds=ds, options=opts, progress=lambda d: sig.progress.emit(d), cancel=cancel,
                      is_current=is_current, journal=workdir / "journal.sxmi")
            if extend_from is not None:
                return engine.extend(extend_from, view, add, workdir, **kw)
            return engine.run(plan, view, workdir, **kw)

        self.state.run_io(job, isolation.bound(self.state, ctx, self._run_done, self._stale_done),
                          isolation.bound(self.state, ctx, self._run_failed, self._stale_done))

    def running_stale(self, cancel) -> bool:
        r = self.running
        return r is None or r["cancel"] is not cancel or bool(r.get("stale"))

    def _on_progress(self, d: dict) -> None:
        if self.running is None:
            return
        self.progress.setValue(int(d.get("done", 0)))
        self.run_status.setText(f"Imputation {d['done']} of {d['total']} done ({d['ok']} ok, {d['failed']} failed).")

    def cancel_run(self) -> None:
        if self.running is not None:
            self.running["cancel"].set()
            self.run_status.setText("Cancelling: the R worker is stopped; the set will be explicitly incomplete.")

    def _stale_done(self, *_a) -> None:
        self.running = None
        self.stale_note = isolation.STALE_NOTE
        self.status.setText(isolation.STALE_NOTE)
        self._sync()

    def _run_failed(self, msg: str) -> None:
        self.running = None
        cid = msg.split("]")[0].lstrip("[") if msg.startswith("[") else ""
        self.run_status.setText(f"The run did not produce a set: {msg}")
        from ...core.registry import RegistryError, refusal_id

        try:
            refusal_id(cid)
            self.run_note.refuse(cid, msg, key="failed", prefix="Failed")
        except RegistryError:
            self.run_note.refuse("mi.engine.r_unavailable", msg, key="failed", prefix="Failed")
        self._sync()

    def _run_done(self, s) -> None:
        from ...mi import store
        from ...mi.capabilities import MIRefusal

        self.running = None
        p = self.state.project
        try:
            store.attach(p, s, self.limits)
        except MIRefusal as e:
            self.run_note.refuse(e.capability_id, f"{e.reason} {e.detail}".strip(), key="failed", prefix="Not stored")
            self._sync()
            return
        self.run_note.allow(key="failed")
        self.state.dirty = True
        self.current_set = s
        txt = f"Set {s.set_id[:12]}: {s.status}, {s.m} of {s.manifest['m_planned']} imputations."
        if not s.eligible_for_pooling:
            from ...mi.capabilities import reason

            txt += f" Not eligible for pooling: {s.manifest.get('status_reason') or reason('mi.store.incomplete')} [mi.store.incomplete]"
        self.run_status.setText(txt)
        self.progress.setValue(s.m)
        self._refresh_sets(select=s.set_id)
        self._show_set_diagnostics()
        self._sync()

    def _show_set_diagnostics(self) -> None:
        from ...mi import diagnostics as DG

        s = self.current_set
        self.diag_var.blockSignals(True)
        self.diag_var.clear()
        if s is not None:
            for n in s.where:
                self.diag_var.addItem(n, n)
        self.diag_var.blockSignals(False)
        if s is None:
            self.diag_view.clear()
            return
        ev = DG.events(s)
        parts = [_table(["planned", "completed", "failed", "status", "reason", "eligible for pooling"],
                        [[_f(ev["m_planned"], "count"), _f(ev["m_completed"], "count"), _f(ev["m_failed"], "count"),
                          ev["status"], ev["status_reason"] or "-", "yes" if ev["eligible_for_pooling"] else "no"]],
                        f"Set {s.set_id}")]
        if ev["failures"]:
            parts.append(_table(["stream", "error"], [[str(f["stream"]), f.get("error", "")] for f in ev["failures"]],
                                "Failed chains"))
        logged = [(e["stream"], x) for e in ev["logged_events"] for x in (e.get("events") or [])]
        parts.append(_table(["stream", "logged event"], [[str(a), json.dumps(b)] for a, b in logged],
                            "mice logged events") if logged else _p("mice logged no events."))
        rv = ev["review"]
        if rv.get("required"):
            parts.append(_p("Review: " + ("acknowledged - " + rv["acknowledged"]["note"] if rv.get("acknowledged")
                                          else "required before pooling (logged events change the imputation model)")))
        if ev["warnings"]:
            parts.append(_table(["warning"], [[str(w)] for w in ev["warnings"]]))
        for n in s.where:
            dp = DG.donor_plausibility(s, n)
            if not dp.get("applicable"):
                continue
            parts.append(_table(["imputation", "imputed", "share of observed values", "distinct donors", "max reuse",
                                 "imputed range"],
                                [[str(r["imputation"]), _f(r["n_imputed"], "count"),
                                  _f(r["share_observed_values"], "probability"), _f(r["distinct_donor_values"], "count"),
                                  _f(r["max_reuse"], "count"), f"[{_f(r['imputed_min'])}, {_f(r['imputed_max'])}]"]
                                 for r in dp["per_imputation"]],
                                f"PMM donors: {n} (observed n = {dp['n_observed']}, range "
                                f"[{_f(dp['observed_min'])}, {_f(dp['observed_max'])}])"))
        self.diag_view.setHtml("".join(parts))
        self._show_diagnostic()

    def _show_diagnostic(self) -> None:
        from ...mi import diagnostics as DG

        s = self.current_set
        name = self.diag_var.currentData()
        self.diag_note.reset()
        if s is None or name is None or s.m == 0:
            self.diag_canvas.set_payload(None)
            self.diag_alt.clear()
            return
        kind = self.diag_kind.currentData()
        if kind == "trace":
            pl = DG.trace_payload(s, name)
        else:
            want = {"density": "mi_density", "ECDF": "mi_ecdf", "histogram": "mi_histogram", "boxes": "mi_box",
                    "categories": "mi_categories"}[kind]
            pl = next((x for x in DG.distribution_payloads(s, name) if x.plot_type == want), None)
            if pl is None:
                self.diag_note.refuse("UI-MI-NO-RESULT", f"No {kind} plot for {name} (the plot type does not apply "
                                      "to this variable's type or the density is not estimable).", self.diag_kind)
        self.diag_canvas.set_payload(pl)
        self.diag_alt.setPlainText(self.diag_canvas.alt_text())

    def acknowledge(self) -> None:
        from ...mi import store
        from ...mi.capabilities import MIRefusal

        s, p = self.current_set, self.state.project
        if s is None or p is None or s.status != "needs_review":
            return
        try:
            s2 = store.acknowledge_review(s, self.review_edit.text())
        except MIRefusal as e:
            self.review_note.refuse(e.capability_id, f"{e.reason} {e.detail}".strip(), key="error")
            return
        self.review_note.allow(key="error")
        p.imputation_sets.entries.pop(s.set_id, None)
        p.imputation_sets._cache.pop(s.set_id, None)
        p.imputation_sets.add(s2, self.limits)
        self.state.dirty = True
        self.current_set = s2
        self._refresh_sets(select=s2.set_id)
        self._show_set_diagnostics()
        self._sync()

    # ===================================================================================================== sets
    def _project_sets(self):
        p = self.state.project
        return p.imputation_sets if p is not None else None

    def _refresh_sets(self, select: str | None = None) -> None:
        from ...mi import store

        ps = self._project_sets()
        sel = select or (self.current_set.set_id if self.current_set is not None else None)
        self.sets_table.blockSignals(True)
        self.sets_table.setRowCount(0)
        rows = list(ps.entries.values()) if ps is not None else []
        for i, e in enumerate(rows):
            self.sets_table.insertRow(i)
            deps = store.dependents(self.state.project, e.set_id)
            rs = ps.replay_status(e.set_id, self.limits)
            if e.archive is None:
                cells = [e.set_id[:12], "deleted", "-", (e.tombstone or {}).get("deleted_at", ""), "-",
                         str(len(deps)), f"unavailable [{rs['capability_id']}]"]
            else:
                try:
                    s = ps.get(e.set_id, self.limits)
                    cells = [e.set_id[:12], s.status, f"{s.m} / {s.manifest['m_planned']}", s.manifest["created_at"],
                             s.manifest["plan"]["plan_id"][:12], str(len(deps)), "available"]
                except Exception as ex:  # noqa: BLE001 - an unreadable set is shown with its integrity refusal
                    cid = getattr(ex, "capability_id", "mi.store.integrity")
                    cells = [e.set_id[:12], f"unreadable [{cid}]", "-", "-", "-", str(len(deps)), f"unavailable [{cid}]"]
            for j, c in enumerate(cells):
                it = QTableWidgetItem(c)
                it.setData(Qt.UserRole, e.set_id)
                self.sets_table.setItem(i, j, it)
            if e.set_id == sel:
                self.sets_table.selectRow(i)
        self.sets_table.blockSignals(False)
        self._fill_set_combos()
        self._fill_mixed_form()
        self._fill_measure_form()
        self._set_selected()

    def _selected_set_id(self) -> str | None:
        r = self.sets_table.currentRow()
        it = self.sets_table.item(r, 0) if r >= 0 else None
        return it.data(Qt.UserRole) if it is not None else None

    def _set_selected(self) -> None:
        ps = self._project_sets()
        sid = self._selected_set_id()
        self.set_info.clear()
        if ps is None or sid is None:
            self._sync_sets()
            return
        e = ps.entries.get(sid)
        if e is not None and e.archive is not None:
            try:
                s = ps.get(sid, self.limits)
            except Exception as ex:  # noqa: BLE001
                self.set_info.setPlainText(f"Unreadable set [{getattr(ex, 'capability_id', 'mi.store.integrity')}]: {ex}")
                self._sync_sets()
                return
            self.current_set = s
            mf = s.manifest
            self.inspect_i.setRange(1, max(1, s.m))
            self.set_info.setHtml(
                _table(["set id", "status", "m completed / planned / failed", "plan id", "seed", "streams",
                        "manifest SHA-256 (trust root)", "lineage"],
                       [[s.set_id, s.status, f"{s.m} / {mf['m_planned']} / {mf['m_failed']}", mf["plan"]["plan_id"],
                         str(mf["plan"]["seed"]), ", ".join(map(str, mf["streams"])), s.manifest_sha256,
                         json.dumps(mf["lineage"])]])
                + _p(mf["privacy"]["note"])
                + "".join(_p(n, bold=True) for n in self._set_notices(s)))
            self._show_set_diagnostics()
        elif e is not None:
            self.set_info.setPlainText(f"Deleted {json.dumps(e.tombstone)}")
        self._sync_sets()
        self._sync()

    @staticmethod
    def _set_notices(s) -> list[str]:
        """v1.6.0 X01 / SX151-KL-01: read-time notices of a stored set (the set and its manifest are unchanged)."""
        from ...analysis.read_time_notices import collapsed_level_notices

        return collapsed_level_notices(s.manifest, s.original)

    def _fill_set_combos(self) -> None:
        ps = self._project_sets()
        for combo in (self.pool_set, self.alt_set, self.cmp_set):
            keep = combo.currentData()
            combo.blockSignals(True)
            combo.clear()
            if ps is not None:
                for e in ps.entries.values():
                    label = f"{e.set_id[:12]} ({e.status})"
                    combo.addItem(label, e.set_id)
            idx = combo.findData(keep) if keep is not None else -1
            if idx < 0 and self.current_set is not None:
                idx = combo.findData(self.current_set.set_id)
            combo.setCurrentIndex(max(idx, 0) if combo.count() else -1)
            combo.blockSignals(False)

    def _sync_sets(self) -> None:
        ps = self._project_sets()
        sid = self._selected_set_id()
        e = ps.entries.get(sid) if ps is not None and sid else None
        avail = e is not None and e.archive is not None
        # SX150-AUD-022: inspect / export only for a set that passed verification; a damaged set can still be deleted
        rs = ps.replay_status(sid, self.limits) if avail else None
        for btn, note in ((self.inspect_btn, self.inspect_note), (self.export_btn, self.export_note),
                          (self.delete_btn, self.delete_note)):
            btn.setEnabled(False)
            if e is None:
                note.refuse("UI-MI-NO-SET", "Select an imputation set in the table.", btn)
            elif not avail:
                from ...mi.capabilities import reason

                note.refuse("mi.store.deleted", reason("mi.store.deleted"), btn)
            elif btn is not self.delete_btn and not rs["available"]:
                note.refuse(rs["capability_id"], rs["reason"], btn)
            else:
                note.allow(btn)
                btn.setEnabled(True)
        self.extend_btn.setEnabled(False)
        if e is None or not avail:
            self.extend_note.refuse("UI-MI-NO-SET", "Select a stored, complete imputation set.", self.extend_btn)
        elif self.running is not None:
            self.extend_note.refuse("UI-MI-RUNNING", "A run is in progress.", self.extend_btn)
        else:
            try:
                ok = ps.get(sid, self.limits).is_complete
            except Exception:  # noqa: BLE001
                ok = False
            if ok:
                self.extend_note.allow(self.extend_btn)
                self.extend_btn.setEnabled(True)
            else:
                from ...mi.capabilities import reason

                self.extend_note.refuse("mi.store.incomplete", "Only a complete set can be extended: "
                                        + reason("mi.store.incomplete"), self.extend_btn)
        verified = avail and rs["available"]
        if verified and not self.inspect_consent.isChecked():
            self.inspect_btn.setEnabled(False)
            self.inspect_note.refuse("mi.store.export_consent", "Showing row-level values needs your explicit "
                                     "consent (tick the box above).", self.inspect_btn)
        if verified and not self.export_consent.isChecked():
            self.export_btn.setEnabled(False)
            self.export_note.refuse("mi.store.export_consent", "A row-level export needs your explicit consent "
                                    "(tick the box above).", self.export_btn)
        if avail and self.running is not None:
            self.delete_btn.setEnabled(False)
            self.delete_note.refuse("UI-MI-RUNNING", "A run is in progress.", self.delete_btn)
        elif avail and not self.delete_confirm.isChecked():
            self.delete_btn.setEnabled(False)
            from ...mi import store

            deps = store.dependents(self.state.project, sid)
            self.delete_note.refuse("mi.store.delete_dependents" if deps else "UI-MI-UNCONFIRMED",
                                    (f"{len(deps)} stored result(s) depend on this set: confirm the deletion above "
                                     "(they stay viewable; their replay becomes unavailable)." if deps else
                                     "Tick the confirmation above to delete this set."), self.delete_btn)

    def compare_imputed(self) -> None:
        """I01: descriptive side-by-side summary of imputed values (selected set vs the chosen set)."""
        from ...mi import pmm_guidance as PG
        from ...mi.capabilities import MIRefusal

        ps = self._project_sets()
        a_id, b_id = self._selected_set_id(), self.cmp_set.currentData()
        if ps is None or not a_id or not b_id or a_id == b_id:
            self.cmp_note.refuse("UI-MI-NO-SET", "Select a set in the table and a different set to compare with.",
                                 self.cmp_btn)
            return
        try:
            out = PG.compare_sets(ps.get(a_id, self.limits), ps.get(b_id, self.limits))
        except MIRefusal as e:
            self.cmp_note.refuse(e.capability_id, f"{e.reason} {e.detail}".strip(), self.cmp_btn)
            return
        except Exception:  # noqa: BLE001
            self.cmp_note.refuse("mi.store.integrity", "A set cannot be read (integrity check failed).", self.cmp_btn)
            return
        self.cmp_note.allow(self.cmp_btn)
        rows = []
        for r in out["rows"]:
            for lab, sid in (("a", a_id), ("b", b_id)):
                x = r[lab]
                rows.append([r["variable"], sid[:12], x["method"] or "-", _f(x["n_imputed"], "count"),
                             "-" if x["mean"] is None else _f(x["mean"]), "-" if x["sd"] is None else _f(x["sd"]),
                             "-" if x["outside_observed_range"] is None else _f(x["outside_observed_range"],
                                                                                "probability"),
                             "-" if x["observed_mean"] is None else _f(x["observed_mean"])])
        self.set_info.setHtml(_table(["variable", "set", "method", "imputed values (all imputations)", "mean", "SD",
                                      "share outside observed range", "observed mean"], rows,
                                     "Imputed values compared (descriptive)") + _p(out["note"]))

    def extend_set(self) -> None:
        """M05: add imputations on the next unused streams (engine.extend): a NEW set, parent imputations unchanged."""
        ps, sid = self._project_sets(), self._selected_set_id()
        if ps is None or sid is None or not self.extend_btn.isEnabled():
            return
        s = ps.get(sid, self.limits)
        try:
            view = self._view_for_set(s)
        except Exception as e:  # noqa: BLE001
            self.extend_note.refuse(getattr(e, "capability_id", "mi.view.stale"), str(e), key="error")
            return
        self.extend_note.allow(key="error")
        self.view = view
        self.run_imputation(extend_from=s, add=int(self.extend_n.value()))

    def inspect(self) -> None:
        ps, sid = self._project_sets(), self._selected_set_id()
        if ps is None or sid is None or not self.inspect_consent.isChecked():
            self._sync_sets()
            return
        from ...mi.capabilities import MIRefusal

        try:
            s = ps.get(sid, self.limits)
        except MIRefusal as e:              # SX150-AUD-022/023: a damaged set is refused with its reason
            self.inspect_note.refuse(e.capability_id, e.reason, key="error")
            return
        i = int(self.inspect_i.value())
        df = s.completed(i)
        shown = df.head(200)
        self.inspect_view.setRowCount(len(shown))
        self.inspect_view.setColumnCount(len(shown.columns) + 1)
        self.inspect_view.setHorizontalHeaderLabels(["row id"] + list(shown.columns))
        for r, (rid, row) in enumerate(shown.iterrows()):
            self.inspect_view.setItem(r, 0, QTableWidgetItem(str(rid)))
            for c, val in enumerate(row.tolist()):
                txt = "" if val is None or (isinstance(val, float) and math.isnan(val)) else (
                    numfmt.fmt_num(val) if isinstance(val, float) else str(val))
                self.inspect_view.setItem(r, c + 1, QTableWidgetItem(txt))
        self.status.setText(f"Showing completed dataset {i} of set {sid[:12]} (first {len(shown)} of {len(df)} rows), "
                            "with your consent. Nothing was exported.")

    def export_set(self, folder: str | None = None) -> Path | None:
        """Explicit opt-in export through a staged, inventoried folder (export.bundle)."""
        from ...export.bundle import ExportError, export_transaction
        from ...mi.capabilities import MIRefusal
        from ...mi.store import ExportConsent

        ps, sid = self._project_sets(), self._selected_set_id()
        if ps is None or sid is None or not self.export_consent.isChecked():
            self._sync_sets()
            return None
        parent = folder or self.export_folder.text().strip()
        if not parent:
            from PySide6.QtWidgets import QFileDialog

            ctx = isolation.capture(self.state)
            parent = QFileDialog.getExistingDirectory(self, "Export into folder")
            if not parent or not isolation.still(self.state, ctx):
                return None
        try:
            s = ps.get(sid, self.limits)
        except MIRefusal as e:              # SX150-AUD-022/023: a damaged set is refused with its reason
            self.export_note.refuse(e.capability_id, f"Nothing exported: {e.reason}", key="error")
            return None
        consent = ExportConsent(row_level=True, include_original=self.export_original.isChecked(),
                                note="explicit opt-in in the Missing Data & Imputation workspace")
        fmt = self.export_format.currentData()
        try:
            with export_transaction(parent, f"imputation_set_{sid[:12]}", True) as tx:
                tx.bundle_kind = "runnable"
                if fmt == "long":
                    rec = {}
                    tx.write_data("imputations_long.csv", lambda pth: rec.update(s.export_long(pth, consent)))
                else:
                    names = ([f"imputation_0_original.csv"] if consent.include_original else []) + \
                        [f"imputation_{i}.csv" for i in range(1, s.m + 1)]
                    stage = tx.scratch() / "individual"
                    rec = s.export_individual(stage, consent)
                    for n in names:
                        data = (stage / n).read_bytes()
                        tx.write_data(n, lambda pth, d=data: Path(pth).write_bytes(d))
                tx.write_text("export_record.json", json.dumps({k: v for k, v in rec.items()}, indent=1), "manifest")
                tx.notes.append("imputation set export with explicit row-level consent; stacked rows are not "
                                "independent observations")
        except (ExportError, MIRefusal, OSError) as e:
            self.export_note.refuse("mi.store.export_consent" if isinstance(e, MIRefusal) else "UI-MI-NO-SET",
                                    f"Nothing exported: {e}", key="error")
            return None
        self.export_note.allow(key="error")
        cols = rec.get("metadata_columns") or {}
        self.status.setText(f"Exported set {sid[:12]} to {tx.final.name} ({fmt}"
                            + (f", original included as {cols.get('imputation', '.imp')} = 0"
                               if consent.include_original else "") + ")."
                            + (f" {rec['metadata_note']}" if rec.get("metadata_note") else ""))
        return tx.final

    def delete_set(self) -> None:
        from ...mi import store
        from ...mi.capabilities import MIRefusal

        p, sid = self.state.project, self._selected_set_id()
        if p is None or sid is None or not self.delete_confirm.isChecked() or self.running is not None:
            self._sync_sets()
            return
        try:
            tomb = store.delete_set(p, sid, confirm=True, reason_text="deleted by the user (workspace)")
        except MIRefusal as e:
            self.delete_note.refuse(e.capability_id, f"{e.reason} {e.detail}".strip(), key="error")
            return
        self.delete_note.allow(key="error")
        self.state.dirty = True
        if self.current_set is not None and self.current_set.set_id == sid:
            self.current_set = None
        self.delete_confirm.setChecked(False)
        self.status.setText(f"Set {sid[:12]} deleted; {len(tomb['dependents'])} dependent result(s) stay viewable "
                            "(replay unavailable [mi.store.deleted]).")
        self._refresh_sets(select=sid)
        self._refresh_history()
        self._sync()

    # ===================================================================================================== pooled
    def _fill_analyses(self) -> None:
        from ...analysis.builders import BY_KEY
        from ...mi import routes

        self.analysis.blockSignals(True)
        self.analysis.clear()
        enabled = [k for k in BY_KEY if routes.mi_pool_allowed(k)]
        for k in enabled:
            r = routes.route_for(k)
            self.analysis.addItem(f"{BY_KEY[k].label}  [{r.route_id}]", k)
        refused = [k for k in BY_KEY if not routes.mi_pool_allowed(k)]
        for k in refused:
            self.analysis.addItem(f"{BY_KEY[k].label}  [refused]", k)
        self.analysis.blockSignals(False)
        lines = []
        for rid in ("MI-R12", "MI-R13", "MI-R14", "MI-R15", "MI-R16", "MI-R18", "MI-R19", "MI-R20", "MI-R22"):
            r = routes.ROUTES[rid]
            lines.append(f"Unavailable: {rid} {r.family}: {r.refusal or r.estimand} [{r.capability_id}]")
        self.refused_view.setText("\n".join(lines))
        self._rebuild_analysis_form()

    def _plan_variables(self) -> list[str]:
        s = self._pool_set_obj()
        if s is not None:
            return [v["name"] for v in s.variables]
        return []

    def _pool_set_obj(self):
        ps = self._project_sets()
        sid = self.pool_set.currentData()
        if ps is None or sid is None:
            return None
        e = ps.entries.get(sid)
        if e is None or e.archive is None:
            return None
        try:
            return ps.get(sid, self.limits)
        except Exception:  # noqa: BLE001
            return None

    def _pool_set_changed(self) -> None:
        self._fill_mixed_form()
        self._fill_measure_form()
        self._rebuild_analysis_form()
        self._sync()

    def _rebuild_analysis_form(self) -> None:
        from ...analysis.builders import BY_KEY
        from ...analysis.framework import eligible
        from ...core import registry
        from .analysis_builder import SlotWidget

        old = {k: w.values() for k, w in self.slot_widgets.items()}
        while self.form_layout.count():
            w = self.form_layout.takeAt(0).widget()
            if w is not None:
                w.setParent(None)
                w.deleteLater()
        self.slot_widgets, self.option_widgets = {}, {}
        key = self.analysis.currentData()
        ds = self._ds()
        if key is None:
            return
        cid, why = registry.mi_pool_refusal(key)
        from ...mi import routes

        r = routes.route_for(key)
        self.route_label.setText(f"Route {r.route_id} ({r.capability_id}): {r.estimand}. Complete-data df: "
                                 f"{r.df_convention}. Imputation model requirement: {r.imputation_requirements}"
                                 if r is not None else f"No MI route: {why} [{cid}]")
        if cid or ds is None:
            return
        spec = BY_KEY[key]
        allowed = set(self._plan_variables())
        for slot in spec.slots:
            names = [(n, ds.var(n).display_name) for n in eligible(ds, slot) if n in allowed]
            box = QGroupBox(f"{slot.label} ({slot.kind})" + ("" if slot.max == 1 else f" {slot.min}-{slot.max}"))
            bl = QVBoxLayout(box)
            w = SlotWidget(slot, names, ds)
            w.setAccessibleName(f"{slot.label} variable(s)")
            vals = old.get(slot.key, [])
            if w.multi:
                w.selector.set_selected([x for x in vals if x in w.selector.names()])
            elif vals:
                i = w.combo.findData(vals[0])
                if i >= 0:
                    w.combo.setCurrentIndex(i)
            w.changed.connect(self._sync)
            bl.addWidget(w)
            self.slot_widgets[slot.key] = w
            self.form_layout.addWidget(box)
        opts = [o for o in spec.options if o.kind in ("choice", "float", "int", "bool", "level")]
        if opts:
            box = QGroupBox("Options")
            form = QFormLayout(box)
            for o in opts:
                form.addRow(o.label, self._option_widget(o, key))
            self.form_layout.addWidget(box)
            for o in opts:
                if o.kind == "level":
                    self._fill_levels(o)
                    for s in (o.slot, *o.extra_slots):
                        if s in self.slot_widgets:
                            self.slot_widgets[s].changed.connect(lambda o=o: self._fill_levels(o))

    def _option_widget(self, o, key: str | None = None) -> QWidget:
        if o.kind in ("choice", "level"):
            w = QComboBox()
            if o.kind == "choice":
                from ...mi import routes

                # only the choices the MI route implements (SX150-AUD-014: no Tukey for pooled ANOVA)
                for val, label in routes.mi_option_choices(key or "", o.key, o.choices or []):
                    w.addItem(label, val)
                w.setCurrentIndex(max(0, w.findData(o.default)))
            else:
                w.addItem("- default -", None)
        elif o.kind == "bool":
            w = QCheckBox()
            w.setChecked(bool(o.default))
        elif o.kind == "int":
            w = QSpinBox()
            w.setRange(int(o.min if o.min is not None else -10**6), int(o.max if o.max is not None else 10**6))
            w.setValue(int(o.default))
        else:
            w = QDoubleSpinBox()
            w.setDecimals(o.decimals)
            w.setRange(o.min if o.min is not None else -1e9, o.max if o.max is not None else 1e9)
            w.setValue(float(o.default))
        w.setAccessibleName(o.label)
        self.option_widgets[o.key] = w
        return w

    def _fill_levels(self, o) -> None:
        from ...analysis.framework import level_pool

        w = self.option_widgets.get(o.key)
        ds = self._ds()
        if w is None or ds is None:
            return
        keep = w.currentData()
        w.blockSignals(True)
        w.clear()
        w.addItem("- default -", None)
        for n in level_pool(o, {k: sw.values() for k, sw in self.slot_widgets.items()}):
            for code in ds.levels(n)[:200]:
                w.addItem(f"{code} = {ds.level_label(n, code)}", code)
        i = w.findData(keep) if keep is not None else -1
        w.setCurrentIndex(max(i, 0))
        w.blockSignals(False)

    def analysis_spec(self):
        """The fixed analysis (routes.MIAnalysisSpec) from the form, or None when incomplete."""
        from ...analysis.builders import BY_KEY
        from ...mi import routes

        key = self.analysis.currentData()
        if key is None or not routes.mi_pool_allowed(key):
            return None
        spec = BY_KEY[key]
        variables = {k: w.values() for k, w in self.slot_widgets.items()}
        for slot in spec.slots:
            if len(variables.get(slot.key, [])) < slot.min:
                return None
        variables = {k: v for k, v in variables.items() if v}
        opts: dict[str, Any] = {}
        for k, w in self.option_widgets.items():
            if isinstance(w, QComboBox):
                if w.currentData() is not None:
                    opts[k] = w.currentData()
            elif isinstance(w, QCheckBox):
                opts[k] = w.isChecked()
            else:
                opts[k] = w.value()
        level = float(opts.get("conf", 0.95))
        grid = parse_grid(self.grid_edit.text()) if self.grid_edit.text().strip() else []
        return routes.MIAnalysisSpec(key, variables, opts, prediction_grid=grid, level=level)

    def _sync_pooled(self) -> None:
        from ...core import registry

        btn, note = self.pool_btn, self.pool_note
        btn.setEnabled(False)
        key = self.analysis.currentData()
        sid = self.pool_set.currentData()
        ps = self._project_sets()
        if self.running is not None:
            note.refuse("UI-MI-RUNNING", "A run or pooled analysis is in progress.", btn)
            return
        if key is not None:
            cid, why = registry.mi_pool_refusal(key)
            if cid:
                note.refuse(cid, why, btn)
                return
        e = ps.entries.get(sid) if ps is not None and sid else None
        if e is None:
            note.refuse("UI-MI-NO-SET", "Run an imputation first (no imputation set in this project).", btn)
            return
        if e.archive is None:
            from ...mi.capabilities import reason

            note.refuse("mi.store.deleted", reason("mi.store.deleted"), btn)
            return
        s = self._pool_set_obj()
        if s is None:
            note.refuse("mi.store.integrity", "The selected set cannot be read (integrity check failed).", btn)
            return
        if not s.eligible_for_pooling:
            from ...mi.capabilities import reason

            note.refuse("mi.store.incomplete", f"{reason('mi.store.incomplete')} (status {s.status}, {s.m} of "
                        f"{s.manifest['m_planned']} imputations)", btn)
            return
        try:
            spec = self.analysis_spec()
        except ValueError as ex:
            note.refuse("UI-MI-NO-ANALYSIS", f"Prediction grid: {ex}", btn)
            return
        if spec is None:
            note.refuse("UI-MI-NO-ANALYSIS", "Choose the analysis variables (from the imputation plan's variables).", btn)
            return
        note.allow(btn)
        btn.setEnabled(True)

    def run_pooled(self) -> None:
        """Fit the fixed analysis in every completed dataset and pool (statexplore.mi.routes) on the R thread."""
        from ...mi import edu_binding, engine, results, routes

        self._sync_pooled()
        if not self.pool_btn.isEnabled():
            return
        s, spec, ds = self._pool_set_obj(), self.analysis_spec(), self._ds()
        ctx = isolation.capture(self.state)
        self.running = {"cancel": threading.Event(), "ctx": ctx, "stale": False, "what": "pool"}
        workdir = Path(self.state._workdir) / "mi_pool" / uuid.uuid4().hex[:12]
        plan = engine.plan_from_manifest(s.manifest)
        self.pooled_view.setHtml(_p("Running the pooled analysis…"))
        self._sync()

        def job(session):
            rec = routes.run(session.worker, ds, spec, s.completed_all(), results.set_identity(s), workdir=workdir)
            edu = edu_binding.edu_values(plan, s, spec, ds, rec)
            return results.pooled_result(rec, s, spec, ds, edu)

        self.state.run_r(job, isolation.bound(self.state, ctx, self._pooled_done, self._stale_done),
                         isolation.bound(self.state, ctx, self._pooled_failed, self._stale_done))

    # ---- v1.6.0 I07: custom contrasts on the shown pooled result ---------------------------------------------------
    def _contrast_base(self):
        """(stored result, its imputation set, locked spec) the editor is bound to, or a (id, reason) refusal."""
        ed = self.con_editor
        r = self.current_result
        if r is None or ed.bound_spec is None or ed.bound_result_id != r.id:
            return ("UI-MI-CON-NO-BASE", "Run or select a pooled regression-type result first; contrasts are defined "
                    "on its coefficients.")
        ps = self._project_sets()
        sid = (r.values.get("imputation_set") or {}).get("set_id")
        e = ps.entries.get(sid) if ps is not None and sid else None
        if e is None or e.archive is None:
            from ...mi.capabilities import reason

            return ("mi.store.deleted", reason("mi.store.deleted"))
        try:
            s = ps.get(sid, self.limits)
        except Exception:  # noqa: BLE001
            return ("mi.store.integrity", "The imputation set of this result cannot be read (integrity check failed).")
        return r, s, ed.bound_spec

    def _sync_contrasts(self) -> None:
        ed = self.con_editor
        btn, note = ed.run_btn, ed.note
        btn.setEnabled(False)
        ed.add_btn.setEnabled(bool(ed.basis) and self.running is None)
        ed.joint_add.setEnabled(bool(ed.basis) and self.running is None)
        if self.running is not None:
            note.refuse("UI-MI-RUNNING", "A run or pooled analysis is in progress.", btn)
            return
        base = self._contrast_base()
        if len(base) == 2:
            note.refuse(base[0], base[1], btn)
            return
        if not (ed.contrasts or ed.joints):
            note.refuse("UI-MI-CON-EMPTY", "Add at least one contrast or joint test.", btn)
            return
        from ...core.refusals import Refused
        from ...mi import contrasts as C

        cs, js, adj = ed.custom()
        try:
            C.normalize(cs, js, adj, ed.level)
        except Refused as r:
            note.refuse(r.rid, f"{r.reason}: {r.detail}", btn)
            return
        note.allow(btn)
        btn.setEnabled(True)

    def contrast_spec(self):
        """The locked stored spec of the bound result + the editor's structured contrasts (routes.MIAnalysisSpec)."""
        from ...mi import routes

        d = self.con_editor.bound_spec or {}
        cs, js, adj = self.con_editor.custom()
        return routes.MIAnalysisSpec(d["production_key"], {k: list(v) for k, v in d["variables"].items()},
                                     dict(d.get("options") or {}), contrasts=dict(d.get("contrasts") or {}),
                                     joint_tests=dict(d.get("joint_tests") or {}),
                                     prediction_grid=list(d.get("prediction_grid") or []), level=float(d.get("level", 0.95)),
                                     contrast_specs=cs, joint_specs=js, contrast_adjust=adj)

    def run_pooled_custom(self) -> None:
        """Rerun the bound result's exact analysis on its imputation set with the custom contrasts (mi.routes)."""
        from ...mi import edu_binding, engine, results, routes

        self._sync_contrasts()
        if not self.con_editor.run_btn.isEnabled():
            return
        _r, s, _d = self._contrast_base()
        bound = self.con_editor.bound_spec or {}
        if bound.get("production_key") in ("mixed_lmm", "mixed_glmm"):     # I04 records: same locked model
            from ...mi.pooled_mixed import MixedPoolSpec

            cs, js, adj = self.con_editor.custom()
            self._start_mixed(MixedPoolSpec(bound["model"], float(bound.get("level", 0.95)), cs, js, adj), s)
            return
        spec, ds = self.contrast_spec(), self._ds()
        ctx = isolation.capture(self.state)
        self.running = {"cancel": threading.Event(), "ctx": ctx, "stale": False, "what": "pool"}
        workdir = Path(self.state._workdir) / "mi_pool" / uuid.uuid4().hex[:12]
        plan = engine.plan_from_manifest(s.manifest)
        self.pooled_view.setHtml(_p("Running the pooled analysis with the custom contrasts…"))
        self._sync()

        def job(session):
            rec = routes.run(session.worker, ds, spec, s.completed_all(), results.set_identity(s), workdir=workdir)
            edu = edu_binding.edu_values(plan, s, spec, ds, rec)
            return results.pooled_result(rec, s, spec, ds, edu)

        self.state.run_r(job, isolation.bound(self.state, ctx, self._pooled_done, self._stale_done),
                         isolation.bound(self.state, ctx, self._pooled_failed, self._stale_done))

    def _pooled_failed(self, msg: str) -> None:
        self.running = None
        self.pooled_view.setHtml(_p(f"The pooled analysis did not complete: {msg}"))
        self._sync()

    def _pooled_done(self, result) -> None:
        self.running = None
        self.state.add_result(result, {})
        self._refresh_history(select=result.id)
        self.show_result(result)
        self._sync()

    def _refresh_history(self, select: str | None = None) -> None:
        from ...mi.results import KINDS

        p = self.state.project
        keep = select or (self.current_result.id if self.current_result is not None else None)
        self.history.blockSignals(True)
        self.history.clear()
        for r in (p.results if p is not None else []):
            if r.kind in KINDS:
                self.history.addItem(f"{r.created_at} {r.title} [{r.status.value}]", r.id)
        i = self.history.findData(keep) if keep else -1
        self.history.setCurrentIndex(i if i >= 0 else self.history.count() - 1)
        self.history.blockSignals(False)

    def _show_history(self) -> None:
        p = self.state.project
        rid = self.history.currentData()
        r = next((x for x in (p.results if p is not None else []) if x.id == rid), None)
        if r is not None:
            self.show_result(r)

    def show_result(self, result) -> None:
        """Render a stored MI result from its sealed record (never refitted); replay availability from the store."""
        from ...mi import records, results as RS

        if result.kind == RS.SENSITIVITY_KIND:
            self.show_sensitivity(result)
            return
        self.current_result = result
        try:
            rec = records.verify(result.values["mi_pooled"])
        except (records.RecordError, KeyError) as e:
            self.pooled_view.setHtml(_p(f"The stored pooled record cannot be shown: {e}"))
            return
        disp = records.display(rec)
        parts = [f"<h3>{html.escape(disp['title'])}</h3>",
                 _p(f"Status: {disp['status']}" + (f" - {disp['message']}" if disp.get("message") else "")
                    + (f" [{rec.get('capability_id')}]" if rec.get("status") not in ("ok", "warning")
                       and rec.get("capability_id") else ""), bold=True)]
        ref = (result.values.get("imputation_set") or {})
        ps = self._project_sets()
        if ps is not None and ref.get("set_id"):
            rs = ps.replay_status(ref["set_id"], self.limits)
            parts.append(_p("Replay: available (the imputation set is stored)." if rs.get("available") else
                            f"Replay unavailable [{rs['capability_id']}]: {rs['reason']} The stored values below are "
                            "shown unchanged."))
        for key, cap in (("pooled", "Pooled estimates (default view; Rubin's rules)"),
                         ("margin_test", "Equivalence / noninferiority test (pooled; the conclusion)"),
                         ("variance", "Within / between / total variance, lambda and FMI"),
                         ("per_imputation", "Per-imputation estimates (OD24)"), ("joint_tests", "Joint tests"),
                         ("contrasts", "Pooled contrasts"), ("marginal_means", "Pooled marginal means"),
                         ("pairwise", "Pooled pairwise contrasts"), ("predictions", "Pooled predictions (MI-R17)"),
                         ("term_identities", "Coefficient identities and coding"),
                         ("custom_contrasts", "Custom pooled contrasts"),
                         ("margin_decisions", "Margin decisions (custom contrasts)"),
                         ("custom_joint_tests", "Custom joint tests"),
                         ("efa_loadings", "Aligned factor loadings after MI (descriptive)")):
            t = disp.get(key)
            if t:
                parts.append(_table(t["columns"], t["rows"], cap))
        flow = rec.get("sample_flow") or {}
        if flow:
            parts.append(_table(["rows in view", "complete cases (original)", "rows with imputed values",
                                 "analysed per imputation"],
                                [[_f(flow.get("rows_in_view"), "count"), _f(flow.get("complete_cases_original"), "count"),
                                  _f(flow.get("rows_with_imputed_values"), "count"),
                                  ", ".join(str(x) for x in flow.get("analysed_per_imputation", []))]],
                                "Sample flow"))
            parts.append(_p(flow.get("note", "")))
        mc = self._mc_precision(rec)
        if mc:
            parts.append(_table(["term", "MC SE", "relative MC SE", "imputations needed for 10%", "suggested additional"],
                                mc, "Monte Carlo precision of the pooled estimates (OD12)"))
        for line in disp.get("refusals") or []:
            parts.append(_p("Unavailable: " + line))
        for n in disp.get("notes") or []:
            parts.append(_p(str(n)))
        parts.append(_p("Provenance: " + disp["provenance"]))
        self.pooled_view.setHtml("".join(parts))
        self.con_editor.load(result, rec, self._ds())
        self._sync_contrasts()
        self._fill_delta_terms(rec)
        self._show_edu()
        self._show_code()

    def _mc_precision(self, rec: dict) -> list[list[str]]:
        from ...mi.plan import monte_carlo_precision

        out = []
        per = rec.get("per_imputation") or []
        for t in rec.get("terms") or []:
            if t.get("status") != "ok":
                continue
            q = [(p.get("estimates") or {}).get(t["term"]) for p in per]
            se = [(p.get("se") or {}).get(t["term"]) for p in per]
            if not per or any(x is None for x in q + se):
                continue
            u = [x * x for x in se]
            try:
                mc = monte_carlo_precision(q, u)
            except Exception:  # noqa: BLE001 - shown only when computable
                continue
            out.append([t["term"], _f(mc.get("mc_se"), "se"), _f(mc.get("relative_mc_se"), "probability"),
                        _f(mc.get("m_needed"), "count"), _f(mc.get("suggest_additional"), "count")])
        return out

    def _lesson_request(self) -> LessonRequest | None:
        return result_request(self, SECTION, self.current_result if self.current_result is not None else self.sens_result)

    # ===================================================================================================== sensitivity
    def _fill_delta_terms(self, rec: dict) -> None:
        keep = self.delta_term.currentData()
        self.delta_term.clear()
        for t in rec.get("terms") or []:
            if t.get("status") == "ok":
                self.delta_term.addItem(t["term"], t["term_r"])
        for c in ((rec.get("custom") or {}).get("contrasts") or []):    # v1.6.0 I07: custom contrasts as estimands
            if c.get("status") == "ok":
                self.delta_term.addItem(f"contrast: {c.get('label', c.get('id'))}", f"contrast:{c.get('id')}")
        i = self.delta_term.findData(keep)
        if i >= 0:
            self.delta_term.setCurrentIndex(i)

    def _sync_sensitivity(self) -> None:
        busy = self.running is not None
        base_ok = self.current_result is not None and self.current_result.kind == "mi_pooled" and \
            (self.current_result.values.get("mi_pooled") or {}).get("status") in ("ok", "warning")
        s = self._pool_set_obj()
        for btn in (self.cc_btn, self.alt_btn, self.lock_btn, self.delta_btn):
            btn.setEnabled(False)
        if busy:
            for btn in (self.cc_btn, self.alt_btn, self.lock_btn, self.delta_btn):
                self.sens_note.refuse("UI-MI-RUNNING", "A run or analysis is in progress.", btn)
            return
        if not base_ok:
            for btn in (self.cc_btn, self.alt_btn, self.lock_btn):
                self.sens_note.refuse("UI-MI-NO-RESULT", "Run a pooled analysis first (Pooled Analyses tab); the "
                                      "sensitivity analyses use its fixed analysis.", btn)
        else:
            for btn in (self.cc_btn, self.alt_btn, self.lock_btn):
                self.sens_note.allow(btn)
                btn.setEnabled(True)
            alt = self.alt_set.currentData()
            if alt is None or (s is not None and alt == s.set_id):
                self.alt_btn.setEnabled(False)
                self.sens_note.refuse("UI-MI-NO-SET", "Choose a DIFFERENT complete imputation set (an alternative "
                                      "plan) to compare with.", self.alt_btn)
        # delta targets (continuous / binary targets of the set's plan)
        keep = self.delta_target.currentData()
        self.delta_target.blockSignals(True)
        self.delta_target.clear()
        if s is not None:
            for v in s.variables:
                if v["role"] == "target":
                    self.delta_target.addItem(f"{v['name']} ({v['measure']})", v["name"])
        i = self.delta_target.findData(keep)
        self.delta_target.setCurrentIndex(i if i >= 0 else (0 if self.delta_target.count() else -1))
        self.delta_target.blockSignals(False)
        if self.sens_plan is None:
            self.sens_note.refuse("UI-MI-SENS-UNLOCKED", "Lock the scenario set first: the delta grid must be "
                                  "prespecified (its hash is recorded before any result).", self.delta_btn)
        elif base_ok:
            why = self._sens_binding_mismatch()
            if why:
                self.sens_note.refuse("UI-MI-SENS-UNLOCKED", f"Not locked for the current selection: {why}.",
                                      self.delta_btn)
            else:
                self.sens_note.allow(self.delta_btn)
                self.delta_btn.setEnabled(True)

    def _sens_binding_mismatch(self) -> str:
        """'' when the locked scenario set belongs to the shown pooled result, its set, analysis and the chosen term
        (v1.5.1, SX150-AUD-011: switching result / term / set after locking never reuses the old lock)."""
        from ...mi import records, routes, sensitivity

        try:
            rec = records.verify(self.current_result.values["mi_pooled"])
            sp = rec["spec"]
            spec = routes.MIAnalysisSpec(sp["production_key"], sp["variables"], sp["options"], sp.get("contrasts", {}),
                                         sp.get("joint_tests", {}), sp.get("prediction_grid", []), sp.get("level", 0.95))
        except Exception as e:  # noqa: BLE001
            return f"the shown pooled result cannot be read ({e})"
        return sensitivity.binding_mismatch(self.sens_plan, rec, spec, self.delta_term.currentData() or "")

    def _base(self):
        """(stored pooled record, set, spec) of the shown pooled result."""
        from ...mi import records, routes

        r = self.current_result
        rec = records.verify(r.values["mi_pooled"])
        ps = self._project_sets()
        s = ps.get(rec["identity"]["set_id"], self.limits)
        sp = rec["spec"]
        spec = routes.MIAnalysisSpec(sp["production_key"], sp["variables"], sp["options"], sp.get("contrasts", {}),
                                     sp.get("joint_tests", {}), sp.get("prediction_grid", []), sp.get("level", 0.95))
        cu = sp.get("custom") or {}            # v1.6.0 I07: the locked custom contrasts belong to the exact spec
        if cu:
            spec.contrast_specs, spec.joint_specs = list(cu.get("contrasts") or []), list(cu.get("joint_tests") or [])
            spec.contrast_adjust = cu.get("adjust", "holm")
        return rec, s, spec

    def run_complete_case(self) -> None:
        from ...mi import results, routes, sensitivity

        if not self.cc_btn.isEnabled():
            return
        try:
            rec, s, spec = self._base()
        except Exception as e:  # noqa: BLE001
            self.sens_note.refuse(getattr(e, "capability_id", "mi.store.integrity"), str(e), key="error")
            return
        ds = self._ds()
        ctx = isolation.capture(self.state)
        self.running = {"cancel": threading.Event(), "ctx": ctx, "stale": False, "what": "cc"}
        self._sync()

        def job(session):
            cc = routes.complete_case(session.worker, ds, spec)
            cmp_ = sensitivity.with_complete_case(rec, cc)
            cmp_["complete_case"] = cc
            cmp_["status"] = "ok" if cc.get("status") == "ok" else cc.get("status", "failed")
            if cc.get("status") != "ok":
                cmp_["message"] = cc.get("message", "")
            return results.sensitivity_result(cmp_, s, spec, ds, f"Complete-case comparator: {spec.production_key}")

        self.state.run_r(job, isolation.bound(self.state, ctx, self._sens_done, self._stale_done),
                         isolation.bound(self.state, ctx, self._sens_failed, self._stale_done))

    def run_alternative(self) -> None:
        from ...mi import edu_binding, engine, records, results, routes, sensitivity

        if not self.alt_btn.isEnabled():
            return
        rec, s, spec = self._base()
        ps = self._project_sets()
        try:
            b = ps.get(self.alt_set.currentData(), self.limits)
            b.require_poolable()
        except Exception as e:  # noqa: BLE001
            self.sens_note.refuse(getattr(e, "capability_id", "mi.store.incomplete"), str(e), key="error")
            return
        ds = self._ds()
        ctx = isolation.capture(self.state)
        self.running = {"cancel": threading.Event(), "ctx": ctx, "stale": False, "what": "alt"}
        self._sync()
        plan_b = engine.plan_from_manifest(b.manifest)

        def job(session):
            rb = routes.run(session.worker, ds, spec, b.completed_all(), results.set_identity(b))
            res_b = results.pooled_result(rb, b, spec, ds, edu_binding.edu_values(plan_b, b, spec, ds, rb))
            cmp_ = sensitivity.compare_plans(rec, records.verify(res_b.values["mi_pooled"]),
                                             labels=(f"set {s.set_id[:8]}", f"set {b.set_id[:8]}"))
            return [res_b, results.sensitivity_result(cmp_, s, spec, ds,
                                                      f"Alternative plan: {s.set_id[:8]} vs {b.set_id[:8]}")]

        self.state.run_r(job, isolation.bound(self.state, ctx, self._sens_done, self._stale_done),
                         isolation.bound(self.state, ctx, self._sens_failed, self._stale_done))

    def lock_scenarios(self) -> None:
        """Prespecify the delta grid (OD: scenarios before results): the SensitivityPlan and its hash are fixed now."""
        from ...mi import engine, mnar, sensitivity
        from ...mi.capabilities import MIRefusal

        if not self.lock_btn.isEnabled():
            return
        self.delta_note.reset()
        try:
            rec, s, spec = self._base()
            target = self.delta_target.currentData()
            if target is None:
                raise MIRefusal("mi.mnar.no_target")
            deltas = tuple(float(x) for x in self.delta_grid.text().replace(";", ",").split(",") if x.strip())
            for d in deltas:
                if not math.isfinite(d):
                    raise MIRefusal("mi.mnar.delta_invalid", repr(d))
            meas = next(v["measure"] for v in s.variables if v["name"] == target)
            scale = {"continuous": "outcome_units", "binary": "log_odds"}.get(meas)
            if scale is None:
                raise MIRefusal("mi.mnar.unsupported_type", f"{target} is {meas}")
            view = self._view_for_set(s)
            plan = engine.plan_from_manifest(s.manifest)
            for d in deltas:            # every scenario is checked before anything runs (refusals with ids)
                mnar.mnar_plan(plan, view, mnar.DeltaScenario.of({target: d}, f"delta {d!r}"))
            term = self.delta_term.currentData() or ""
            sp = sensitivity.SensitivityPlan(target, scale, deltas, 0.0, float(rec.get("level", 0.95)),
                                             self.delta_rationale.text().strip(),
                                             binding=sensitivity.plan_binding(rec, spec, term))
            sensitivity.validate_plan(self._ds(), sp)
        except MIRefusal as e:
            self.delta_note.refuse(e.capability_id, f"{e.reason} {e.detail}".strip(), self.lock_btn)
            return
        except sensitivity.SensitivityRefusal as e:
            self.delta_note.refuse(SENS_REFUSAL_IDS.get(e.reason, "mi.mnar.delta_invalid"), e.message, self.lock_btn)
            return
        except ValueError as e:
            self.delta_note.refuse("mi.mnar.delta_invalid", f"the grid must be numbers separated by commas ({e})",
                                   self.lock_btn)
            return
        self.sens_plan = sp
        self.sens_view.setHtml(_p(f"Scenario set locked BEFORE any result: target {target}, scale {scale}, deltas "
                                  f"{', '.join(_f(d) for d in deltas)}, reference 0; for pooled result "
                                  f"{self.current_result.id}, set {s.set_id[:12]}, term {term or '-'}; plan hash "
                                  f"{sp.plan_hash()}.",
                                  bold=True) + _p(sensitivity.DISCLAIMER))
        self._sync()

    def _view_for_set(self, s):
        """The frozen view of a stored set, rebuilt from its manifest and verified against the plan's view hash."""
        from ...mi import missingness as M
        from ...mi.capabilities import MIRefusal

        if self.view is not None and self.view.view_hash == s.manifest["plan"]["view_hash"] and self._view_current():
            return self.view
        vd = s.manifest["view"]
        spec = M.MissingSpec.from_dict(vd["spec"])
        keys = {k: r for k, r in vd.get("design_keys", [])}
        view = M.freeze_view(self._ds(), [v["name"] for v in vd["variables"]], spec, part=vd.get("part", "train"),
                             design_keys=keys)
        if view.view_hash != s.manifest["plan"]["view_hash"]:
            raise MIRefusal("mi.view.stale", "the current data no longer reproduce the set's frozen view")
        return view

    def run_delta(self) -> None:
        from ...mi import engine, mnar, results, sensitivity

        if not self.delta_btn.isEnabled() or self.sens_plan is None:
            return
        rec, s, spec = self._base()
        sp = self.sens_plan
        term = self.delta_term.currentData() or ""
        why = self._sens_binding_mismatch()
        if why:
            self.delta_note.refuse("UI-MI-SENS-UNLOCKED", f"Not locked for the current selection: {why}.",
                                   self.delta_btn)
            return
        ds = self._ds()
        try:
            view = self._view_for_set(s)
        except Exception as e:  # noqa: BLE001
            self.delta_note.refuse(getattr(e, "capability_id", "mi.view.stale"), str(e), self.delta_btn)
            return
        plan = engine.plan_from_manifest(s.manifest)
        ctx = isolation.capture(self.state)
        cancel = threading.Event()
        self.running = {"cancel": cancel, "ctx": ctx, "stale": False, "what": "delta"}
        workdir = Path(self.state._workdir) / "mi_delta" / uuid.uuid4().hex[:12]
        from ...rbridge.locate import find_rscript

        opts = engine.RunOptions(rscript=str(find_rscript(self.state.rscript_setting() or None) or "") or None,
                                 limits=self.limits)
        scenarios = [mnar.DeltaScenario.of({sp.target: d}, f"delta {d!r}") for d in sp.deltas]
        self.sens_view.setHtml(self.sens_view.toHtml() + _p("Running the prespecified scenarios…"))
        self._sync()

        def job():
            sets = mnar.run_scenarios(plan, view, scenarios, workdir, ds=ds, options=opts, cancel=cancel)
            from ...rbridge.worker import RWorker

            w = RWorker(opts.rscript)
            w.start()
            try:
                sc = [sensitivity.Scenario(d, x.completed_all(), results.set_identity(x)) if x.is_complete else
                      sensitivity.Scenario(d, [], results.set_identity(x)) for d, x in zip(sp.deltas, sets)]
                out = sensitivity.delta_sensitivity(w, ds, spec, sp, sc, term=term, workdir=workdir / "pool")
            finally:
                w.stop()
            out["scenario_sets"] = [{"delta": d, "set_id": x.set_id, "status": x.status,
                                     "scenario_hash": x.manifest.get("scenario_hash", "")}
                                    for d, x in zip(sp.deltas, sets)]
            return results.sensitivity_result(out, s, spec, ds, f"MNAR delta sensitivity: {sp.target} "
                                              f"({len(sp.deltas)} scenarios)")

        self.state.run_io(job, isolation.bound(self.state, ctx, self._sens_done, self._stale_done),
                          isolation.bound(self.state, ctx, self._sens_failed, self._stale_done))

    def _sens_failed(self, msg: str) -> None:
        self.running = None
        self.sens_view.setHtml(_p(f"The sensitivity analysis did not complete: {msg}"))
        self._sync()

    def _sens_done(self, out) -> None:
        self.running = None
        results = out if isinstance(out, list) else [out]
        for r in results:
            self.state.add_result(r, {})
        self._refresh_history()
        self.show_sensitivity(results[-1])
        self._sync()

    def show_sensitivity(self, result) -> None:
        from ...mi import results as RS

        self.sens_result = result
        try:
            body = RS.verify_sensitivity(result.values["mi_sensitivity"])
        except Exception as e:  # noqa: BLE001
            self.sens_view.setHtml(_p(f"The stored sensitivity record cannot be shown: {e}"))
            return
        parts = [f"<h3>{html.escape(result.title)}</h3>"]
        if body.get("status") not in ("ok", None):
            parts.append(_p(f"Status: {body.get('status')} - {body.get('message', '')}", bold=True))
        if body.get("plan"):
            pl = body["plan"]
            parts.append(_p(f"Prespecified scenario set (hash {pl.get('plan_hash')}): target {pl['target']}, scale "
                            f"{pl['scale']}, deltas {', '.join(_f(d) for d in pl['deltas'])}; rationale: "
                            f"{pl.get('rationale') or '-'}."))
        for t in RS.sensitivity_tables(body):
            parts.append(_table(t.columns, t.rows, t.name))
        if RS.margin_summary(body):
            parts.append(_p(RS.margin_summary(body), bold=True))
        for key in ("label", "disclaimer", "note", "scale_description"):
            if body.get(key):
                parts.append(_p(str(body[key])))
        for n in body.get("notes") or []:
            parts.append(_p(str(n)))
        if body.get("sign_reversal"):
            parts.append(_p("The pooled estimate changes sign across the prespecified scenarios.", bold=True))
        self.sens_view.setHtml("".join(parts))

    # ===================================================================================================== code & audit
    def _show_code(self) -> None:
        kind = self.code_kind.currentData()
        self.code_note.reset()
        text = ""
        s = self.current_set
        if kind == "plan":
            if self.plan is not None:
                text = json.dumps(json.loads(self.plan.to_json()), indent=1)
            elif s is not None:
                text = json.dumps(s.manifest["plan"], indent=1)
        elif kind in ("set", "manifest") and s is not None:
            if kind == "manifest":
                text = json.dumps(s.manifest, indent=1, default=str)
            else:
                inp = s.manifest["inputs"]
                ks = s.manifest["streams"]
                pl = s.manifest["plan"]
                text = ("# Exact reproduction of imputation set " + s.set_id + " (ordinary R; needs the set's "
                        "data.csv / where.csv written by its export of inputs)\n" + inp["setup_script"]
                        + inp["chain_function"]
                        + f"sx_chains <- lapply(c({', '.join(f'{k}L' for k in ks)}), function(k) "
                        f"tryCatch(sx_chain(k, {int(pl['seed'])}L, {int(pl['maxit'])}L), finally = "
                        "RNGkind(\"Mersenne-Twister\", \"Inversion\", \"Rejection\")))\n")
        elif kind == "pooled" and self.current_result is not None:
            text = self.current_result.script
        self.code_view.setPlainText(text)
        if not text:
            self.code_note.refuse("UI-MI-NO-RESULT", "Nothing of this kind is shown yet (no plan, set or pooled "
                                  "result).", self.code_kind)

    def _withdrawn(self) -> bool:
        r = self.current_result
        return r is None or self.state.project is None or r not in self.state.project.results

    def _show_edu(self) -> None:
        from ...export.edu_code import for_result
        from ..edu_code_panel import EduCodePanel

        if self.edu_panel is not None:
            self.edu_panel.setParent(None)
            self.edu_panel.deleteLater()
            self.edu_panel = None
        self.edu_note.reset()
        r = self.current_result
        if r is None:
            self.edu_note.refuse("UI-MI-NO-RESULT", "Run or open a pooled analysis to see its educational code.",
                                 key="none")
            return
        self.result = r
        self.dataset = self._ds()
        self.edu_panel = EduCodePanel(for_result(r), self, exportable=False)
        self.edu_host.addWidget(self.edu_panel)
