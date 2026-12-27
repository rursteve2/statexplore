"""Statistical Screening workspace (Alpha.4 C-04 / C-05): one-predictor association tests of one outcome over a family
declared before the run, adjusted for multiplicity; the user may hand an explicit candidate list to Automated Model
Discovery (with provenance). Nothing is selected or fitted for the user."""
from __future__ import annotations

import html
import math
from typing import Any

from PySide6.QtCore import QSortFilterProxyModel, Qt
from PySide6.QtGui import QStandardItem, QStandardItemModel
from PySide6.QtWidgets import (
    QAbstractItemView, QCheckBox, QComboBox, QDoubleSpinBox, QFormLayout, QGroupBox, QHBoxLayout, QLabel, QLineEdit,
    QMessageBox, QPushButton, QSplitter, QTableView, QTableWidget, QTableWidgetItem, QTextBrowser, QVBoxLayout,
    QWidget,
)

from ...analysis import multiplicity as M
from ...analysis import screening as S
from ...core.variables import Storage
from ..isolation import STALE_NOTE, bound, capture, live
from ..result_view import render
from ..state import AppState
from ..widgets.layout import section_scroll
from ..widgets.searchable import make_searchable
from ..widgets.variable_selector import VariableSelector
from ..teach_link import learn_button, result_request  # v1.5 Teaching Studio 2.0
from .eda import CodeDialog

SORT_ROLE = Qt.UserRole + 1
COLUMNS = ("Use", "Predictor", "Method", "Status", "n", "Missing", "Effect", "CI", "Statistic", "df", "p",
           "Adjusted p", "log10 adjusted p")
LOG10_FLOOR = -300.0


def p_display(p: float | None, log10_p: float | None) -> str:
    """A p-value for display: below 1e-300 the bound plus the exact log10 magnitude (never 'p = 0'); A11: the shared
    p convention of core.numfmt (or the stored values in the exact view)."""
    from ...core import numfmt

    if log10_p is None:
        return "—"
    if numfmt.show_exact():
        return numfmt.raw(p) + f" (log10 p = {numfmt.raw(log10_p)})"
    if log10_p < LOG10_FLOOR or not p:
        return f"< 1e-300 (log10 p = {log10_p:.2f})"
    return numfmt.fmt_p(p, log10_p=log10_p)


def _num(v: float | None, digits: int = 4, kind: str = "estimate") -> str:
    """A11: display policy (exact view: the stored value). `digits` is kept for callers; the policy decides."""
    from ...core import numfmt

    if v is None:
        return "—"
    return numfmt.raw(v) if numfmt.show_exact() else numfmt.fmt_num(v, kind=kind)


def _item(text: str, sort: Any) -> QStandardItem:
    it = QStandardItem(text)
    it.setEditable(False)
    # sortable by the NUMBER (log p for p columns), never by the formatted string; missing values sort last
    it.setData(sort if sort is not None else math.inf, SORT_ROLE)
    return it


class ScreeningPage(QWidget):
    SEND_TIP = ("Hands over the predictors you ticked (your choice, not a rule) with the provenance of this screening "
                "run. Nothing is fitted.")

    def __init__(self, state: AppState):
        super().__init__()
        self.state = state
        self.current = None
        self._ctx = None            # EXT-A7-03: the project the shown screening belongs to
        self.tests: list[S.PlannedTest] = []
        self.references: dict[str, Any] = {}
        left = QWidget()
        ll = QVBoxLayout(left)
        about = QGroupBox("About screening")
        al = QVBoxLayout(about)
        self.about = QLabel(S.ABOUT)
        self.about.setWordWrap(True)
        self.about.setTextFormat(Qt.RichText)
        al.addWidget(self.about)
        ll.addWidget(about)

        vbox = QGroupBox("Outcome and predictors (one test per predictor, in this order)")
        vf = QFormLayout(vbox)
        self.outcome = make_searchable(QComboBox())
        self.outcome.currentIndexChanged.connect(self._outcome_changed)
        vf.addRow("Outcome", self.outcome)
        self.event_combo = QComboBox()
        self.event_combo.setToolTip("Binary outcome: the category whose odds / mean difference is reported")
        self.event_combo.currentIndexChanged.connect(self._invalidate)
        vf.addRow("Event category (binary outcome)", self.event_combo)
        self.count_chk = QCheckBox("The outcome is a count of events (whole numbers >= 0)")
        self.count_chk.setToolTip("Declare it: a count is never inferred from integer values. Count outcomes use "
                                  "one-predictor Poisson / NB2 / quasi-Poisson regressions.")
        self.count_chk.toggled.connect(self._invalidate)
        vf.addRow(self.count_chk)
        self.pred_sel = VariableSelector(selected_first=True, orderable=True, max_height=220)
        self.pred_sel.changed.connect(self._invalidate)
        vf.addRow(self.pred_sel)
        ll.addWidget(vbox)

        dbox = QGroupBox("Design (declare it; never inferred from the data)")
        dfm = QFormLayout(dbox)
        self.design_combo = QComboBox()
        for k, v in S.DESIGNS.items():
            self.design_combo.addItem(v, k)
        self.design_combo.currentIndexChanged.connect(self._design_changed)
        dfm.addRow("Design", self.design_combo)
        self.svy_weight, self.svy_psu, self.svy_strata, self.svy_fpc = QComboBox(), QComboBox(), QComboBox(), QComboBox()
        self.svy_lonely = QComboBox()
        from ...analysis.survey import LONELY_PSU

        for k, v in LONELY_PSU.items():
            self.svy_lonely.addItem(v, k)
        self.svy_nest = QCheckBox("PSU codes are only unique within strata (nest)")
        self.svy_nest.setChecked(True)
        self.svy_pooled = QCheckBox("I confirm this weight is valid for rows pooled across waves")
        self.rank_scores = QComboBox()
        for k, v in S.RANK_SCORES.items():
            self.rank_scores.addItem(v, k)
        self.svy_rows = []
        for label, w in (("Sampling weight", self.svy_weight), ("PSU / cluster", self.svy_psu),
                         ("Strata", self.svy_strata), ("Finite population correction", self.svy_fpc),
                         ("Single-PSU strata", self.svy_lonely), ("Rank-test scores", self.rank_scores)):
            dfm.addRow(label, w)
            w.currentIndexChanged.connect(self._invalidate)
            self.svy_rows.append(w)
        for w in (self.svy_nest, self.svy_pooled):
            dfm.addRow(w)
            w.toggled.connect(self._invalidate)
            self.svy_rows.append(w)
        ll.addWidget(dbox)

        mbox = QGroupBox("Method for each kind of pair (suggested first; confirm)")
        mf = QFormLayout(mbox)
        self.method_combos: dict[str, QComboBox] = {}
        for pt, (desc, methods) in S.PAIR_TYPES.items():
            c = QComboBox()
            for m in methods:
                c.addItem(S.METHODS[m], m)
            c.currentIndexChanged.connect(self._invalidate)
            self.method_combos[pt] = c
            mf.addRow(desc[0].upper() + desc[1:], c)
        ll.addWidget(mbox)

        obox = QGroupBox("Hypotheses, sample and family (defined before the run)")
        of = QFormLayout(obox)
        self.alt = QComboBox()
        for k, v in S.ALTERNATIVES.items():
            self.alt.addItem(v, k)
        self.alt.setToolTip("Applies to the one-degree-of-freedom tests (correlations, two-group comparisons, logistic "
                            "slope); omnibus tests (ANOVA, Kruskal-Wallis, table tests) are always two-sided.")
        self.conf = QDoubleSpinBox()
        self.conf.setRange(0.5, 0.999)
        self.conf.setDecimals(3)
        self.conf.setSingleStep(0.01)
        self.conf.setValue(0.95)
        self.sample = QComboBox()
        for k, v in S.SAMPLE_POLICIES.items():
            self.sample.addItem(v, k)
        self.adjust = QComboBox()
        for k, v in M.METHODS.items():
            self.adjust.addItem(v, k)
        self.adjust.setCurrentIndex(self.adjust.findData(M.DEFAULT_METHOD))
        self.denominator = QComboBox()
        for k, v in S.DENOMINATOR_POLICIES.items():
            self.denominator.addItem(v, k)
        self.family_name = QLineEdit()
        self.family_name.setPlaceholderText("e.g. 'Screening of blood pressure, baseline covariates'")
        for w in (self.alt, self.sample, self.adjust, self.denominator):
            w.currentIndexChanged.connect(self._invalidate)
        self.conf.valueChanged.connect(self._invalidate)
        self.family_name.textChanged.connect(self._invalidate)
        of.addRow("Alternative", self.alt)
        of.addRow("Confidence level", self.conf)
        of.addRow("Sample policy", self.sample)
        of.addRow("Multiplicity adjustment", self.adjust)
        of.addRow("Adjustment denominator", self.denominator)
        of.addRow("Family name", self.family_name)
        ll.addWidget(obox)

        pbox = QGroupBox("Planned tests (review before running)")
        pl = QVBoxLayout(pbox)
        self.preview_btn = QPushButton("Preview planned tests")
        self.preview_btn.clicked.connect(self._preview)
        pl.addWidget(self.preview_btn)
        self.plan_table = QTableWidget(0, 6)
        self.plan_table.setAccessibleName("Planned tests")
        self.plan_table.setHorizontalHeaderLabels(["Predictor", "Kind of pair", "Method", "Reference", "Estimand",
                                                   "Status"])
        self.plan_table.setMinimumHeight(160)
        pl.addWidget(self.plan_table)
        self.confirm = QCheckBox("I confirm these tests, the sample policy and the family (defined before seeing "
                                 "any result)")
        self.confirm.setEnabled(False)
        self.confirm.toggled.connect(self._sync_buttons)
        pl.addWidget(self.confirm)
        brow = QHBoxLayout()
        self.run_btn = QPushButton("Run screening")
        self.run_btn.clicked.connect(self._run)
        self.code_btn = QPushButton("View Code")
        self.code_btn.setEnabled(False)
        self.code_btn.clicked.connect(self._view_code)
        brow.addWidget(self.run_btn)
        brow.addWidget(self.code_btn)
        self.learn_btn = learn_button(self, "Statistical Screening", lambda: result_request(
            self, "Statistical Screening", self.current, self._ctx) if self._shown() else None, ["cross:X08"])
        brow.addWidget(self.learn_btn)
        pl.addLayout(brow)
        ll.addWidget(pbox)
        ll.addStretch()
        scroll = section_scroll(left, 460)

        right = QWidget()
        rl = QVBoxLayout(right)
        self.model = QStandardItemModel(0, len(COLUMNS))
        self.model.setHorizontalHeaderLabels(list(COLUMNS))
        self.proxy = QSortFilterProxyModel(self)
        self.proxy.setSourceModel(self.model)
        self.proxy.setSortRole(SORT_ROLE)
        self.table = QTableView()
        self.table.setAccessibleName("Screening results")
        self.table.setModel(self.proxy)
        self.table.setSortingEnabled(True)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        rl.addWidget(self.table, 3)
        trow = QHBoxLayout()
        self.send_btn = QPushButton("Send selected to Automated Model Discovery")
        self.send_btn.setToolTip(self.SEND_TIP)
        self.send_btn.setEnabled(False)
        self.send_btn.clicked.connect(self._send)
        trow.addWidget(self.send_btn)
        trow.addStretch()
        rl.addLayout(trow)
        from ..widgets.refusal_note import RefusalNote

        self.send_note = RefusalNote("Send to Automated Model Discovery")   # A08: why the record is not sent, visible
        rl.addWidget(self.send_note)
        self.output = QTextBrowser()
        rl.addWidget(self.output, 2)
        split = QSplitter()
        split.addWidget(scroll)
        split.addWidget(right)
        split.setSizes([480, 900])

        lay = QVBoxLayout(self)
        t = QLabel("Statistical Screening")
        t.setObjectName("pageTitle")
        lay.addWidget(t)
        self.caution = QLabel("<b>Caution:</b> " + html.escape(S.CAUTION))
        self.caution.setWordWrap(True)
        self.caution.setTextFormat(Qt.RichText)
        self.caution.setStyleSheet("background: #fff4e5; color: #5d4037; padding: 6px; border: 1px solid #f0c27b;")
        lay.addWidget(self.caution)
        lay.addWidget(split, 1)
        state.project_changed.connect(self._reload)
        state.project_changed.connect(self._clear_output)
        state.metadata_changed.connect(self._reload)
        self._busy = False
        state.busy_changed.connect(self._on_busy)
        self._reload()

    def _clear_output(self) -> None:
        """EXT-A7-03: a project switch withdraws the previous project's result and its actions."""
        self.current, self._ctx = None, None
        self.record_problems = []
        self.model.removeRows(0, self.model.rowCount())
        self.output.clear()
        self.code_btn.setEnabled(False)
        self.send_btn.setEnabled(False)
        self.send_btn.setToolTip(self.SEND_TIP)         # A08: no stale reason after a switch / cleared output
        self.send_note.reset()

    def _shown(self) -> bool:
        return self.current is not None and live(self.state, self._ctx)

    def _view_code(self) -> None:
        if self._shown():
            CodeDialog(self.current, self, dataset=self.state.dataset).exec()

    # ---- form ---------------------------------------------------------------------------------------------------
    def _design_changed(self, *_: Any) -> None:
        """Survey: the design fields and the design-based methods (SURVEY_PAIR_TYPES) replace the ordinary ones."""
        survey = self.design_combo.currentData() == "survey"
        for w in self.svy_rows:
            w.setEnabled(survey)
        for pt, c in self.method_combos.items():
            c.blockSignals(True)
            c.clear()
            for m in (S.SURVEY_PAIR_TYPES.get(pt, ()) if survey else S.PAIR_TYPES[pt][1]):
                c.addItem(S.METHODS[m], m)
            c.setEnabled(c.count() > 0)
            c.blockSignals(False)
        self._invalidate()

    def survey_design(self) -> dict[str, Any] | None:
        if self.design_combo.currentData() != "survey":
            return None
        from ...analysis.survey import SurveyDesign

        return SurveyDesign(weight=self.svy_weight.currentData(), psu=self.svy_psu.currentData(),
                            strata=self.svy_strata.currentData(), fpc=self.svy_fpc.currentData(),
                            nest=self.svy_nest.isChecked(), lonely_psu=self.svy_lonely.currentData(),
                            pooled_waves_ack=self.svy_pooled.isChecked()).to_dict()

    def _reload(self) -> None:
        ds = self.state.dataset
        svy = (self.svy_weight, self.svy_psu, self.svy_strata, self.svy_fpc)
        keep_svy = {w: w.currentData() for w in svy}
        for w in svy:
            w.blockSignals(True)
            w.clear()
            w.addItem("(none)", None)
            if ds is not None:
                for v in ds.variables.values():
                    if v.storage is Storage.DATETIME or (w in (self.svy_weight, self.svy_fpc)
                                                         and v.storage is not Storage.NUMERIC):
                        continue
                    w.addItem(v.display_name, v.name)
            w.setCurrentIndex(max(0, w.findData(keep_svy[w])))
            w.blockSignals(False)
        if not hasattr(self, "_design_init"):
            self._design_init = True
            self._design_changed()
        keep = self.outcome.currentData()
        self.outcome.blockSignals(True)
        self.outcome.clear()
        self.outcome.addItem("— choose —", None)
        names = []
        if ds is not None:
            for v in ds.variables.values():
                if v.storage is Storage.DATETIME or v.role.value in ("id", "excluded"):
                    continue
                self.outcome.addItem(f"{v.display_name}  ·  {v.measure.value}", v.name)
                names.append(v.name)
        self.outcome.setCurrentIndex(max(0, self.outcome.findData(keep)))
        self.outcome.blockSignals(False)
        self._names = names
        self._outcome_changed()

    def _outcome_changed(self, *_: Any) -> None:
        ds = self.state.dataset
        out = self.outcome.currentData()
        keep = self.pred_sel.selected()
        deco = (lambda n: f"  ·  {ds.var(n).measure.value}") if ds is not None else None
        self.pred_sel.blockSignals(True)
        self.pred_sel.set_variables(ds, [n for n in getattr(self, "_names", []) if n != out], decorate=deco)
        self.pred_sel.set_selected([n for n in keep if n != out])
        self.pred_sel.blockSignals(False)
        self.event_combo.blockSignals(True)
        self.event_combo.clear()
        if ds is not None and out:
            kind, _ = S.classify(ds, out)
            if kind == "binary":
                levels = S._observed_levels(ds, out)
                for c in levels:
                    self.event_combo.addItem(ds.level_label(out, c), c)
                self.event_combo.setCurrentIndex(len(levels) - 1)   # visible, explicit default: the second category
        self.event_combo.setEnabled(self.event_combo.count() > 0)
        self.event_combo.blockSignals(False)
        self.references = {}
        self._invalidate()

    def spec(self) -> S.ScreeningSpec:
        return S.ScreeningSpec(
            outcome=self.outcome.currentData(), predictors=self.pred_sel.selected(),
            methods={pt: c.currentData() for pt, c in self.method_combos.items() if c.currentData()},
            event=self.event_combo.currentData() if self.event_combo.isEnabled() else None,
            references=dict(self.references), alternative=self.alt.currentData(), conf=round(self.conf.value(), 3),
            sample_policy=self.sample.currentData(), adjust=self.adjust.currentData(),
            denominator=self.denominator.currentData(), family_name=self.family_name.text().strip(),
            design=self.design_combo.currentData(), survey=self.survey_design(),
            outcome_kind="count" if self.count_chk.isChecked() else "", rank_scores=self.rank_scores.currentData())

    def _invalidate(self, *_: Any) -> None:
        """Any change of the plan withdraws the confirmation (the user reviews the plan that will actually run)."""
        self.tests = []
        self.plan_table.setRowCount(0)
        self.confirm.setChecked(False)
        self.confirm.setEnabled(False)
        self._sync_buttons()

    def _on_busy(self, busy: bool) -> None:
        self._busy = bool(busy)
        self._sync_buttons()

    def _sync_buttons(self, *_: Any) -> None:
        self.run_btn.setEnabled(bool(self.tests) and self.confirm.isChecked() and not self._busy)

    def _preview(self) -> bool:
        ds = self.state.dataset
        if ds is None:
            return False
        try:
            tests = S.plan(ds, self.spec())
        except S.ScreeningError as e:
            self._invalidate()
            QMessageBox.information(self, "Statistical screening", str(e))
            return False
        self._invalidate()
        self.tests = tests
        self.plan_table.setRowCount(len(tests))
        self.plan_table.setToolTip("Family id (exact hypotheses, design and adjustment): " + S.family_id(self.spec(), tests))
        for i, t in enumerate(tests):
            self.plan_table.setItem(i, 0, QTableWidgetItem(ds.var(t.predictor).display_name))
            self.plan_table.setItem(i, 1, QTableWidgetItem(S.PAIR_TYPES[t.pair_type][0] if t.pair_type else ""))
            self.plan_table.setItem(i, 2, QTableWidgetItem(S.METHODS.get(t.method, "") if t.evaluated else ""))
            if t.evaluated and t.reference is not None and t.pair_type in ("cont_bin", "bin_cat", "count_bin",
                                                                            "count_cat", "cont_cat"):
                combo = QComboBox()
                for c in S._observed_levels(ds, t.predictor):
                    combo.addItem(ds.level_label(t.predictor, c), c)
                combo.setCurrentIndex(max(0, combo.findData(t.reference)))
                combo.currentIndexChanged.connect(lambda _i, n=t.predictor, c=combo: self._set_reference(n, c))
                self.plan_table.setCellWidget(i, 3, combo)
            else:
                ref = "" if t.reference is None else ds.level_label(
                    self.outcome.currentData() if t.pair_type == "bin_cont" else t.predictor, t.reference)
                self.plan_table.setItem(i, 3, QTableWidgetItem(ref))
            self.plan_table.setItem(i, 4, QTableWidgetItem(t.estimand))
            self.plan_table.setItem(i, 5, QTableWidgetItem(f"refused: {t.refusal}" if t.refusal else "planned"))
        self.plan_table.resizeColumnsToContents()
        self.confirm.setEnabled(any(t.evaluated for t in tests))
        return True

    def _set_reference(self, name: str, combo: QComboBox) -> None:
        self.references[name] = combo.currentData()
        self._preview()

    # ---- run ----------------------------------------------------------------------------------------------------
    def _run(self) -> None:
        ds = self.state.dataset
        if ds is None or not self.tests or not self.confirm.isChecked():
            return
        spec = self.spec()
        try:
            # EXT-A4-05: the exact hypotheses (event, reference, direction, design), not only the readable keys
            if S.plan_identity(S.plan(ds, spec)) != S.plan_identity(self.tests):
                raise S.ScreeningError("The plan changed after it was confirmed; preview and confirm it again.")
        except S.ScreeningError as e:
            self._invalidate()
            QMessageBox.information(self, "Statistical screening", str(e))
            return
        self.output.setHtml("<p>Running in R…</p>")
        ctx = capture(self.state)
        stale = lambda: self.output.setHtml(f"<p>{STALE_NOTE}</p>")  # noqa: E731
        self.state.run_r(lambda s: S.run(s, ds, spec), bound(self.state, ctx, lambda out: self._done(out, ctx), stale),
                         bound(self.state, ctx, lambda m: self.output.setHtml(
                             f"<p style='color:#c62828'>{html.escape(m)}</p>"), stale))

    def _done(self, out, ctx=None) -> None:
        result, artifacts = out
        self.state.add_result(result, artifacts)
        self.current, self._ctx = result, ctx if ctx is not None else capture(self.state)
        self.code_btn.setEnabled(True)
        self.show_result(result)
        render(self.output, result, artifacts)

    def show_result(self, result) -> None:
        from ...core import numfmt

        self.model.removeRows(0, self.model.rowCount())
        rec = result.values.get("screening") or {}
        problems = S.validate_record(rec) if rec else []
        self.record_problems = problems           # EXT-A4-06: an inconsistent stored record is shown, never transferred
        for h in rec.get("hypotheses", []):
            use = QStandardItem()
            use.setCheckable(True)
            use.setEditable(False)
            use.setCheckState(Qt.Unchecked)     # nothing is pre-selected: the choice is the user's
            use.setData(h["predictor"], Qt.UserRole)
            use.setData(0, SORT_ROLE)
            ci = "—"
            if h.get("ci_low") is not None or h.get("ci_high") is not None:
                ci = f"[{_num(h.get('ci_low'))}, {_num(h.get('ci_high'))}]"
                if h.get("effect") is not None and not numfmt.show_exact():     # A11: effect and ends kept apart
                    it = numfmt.fmt_interval(h["effect"], h.get("ci_low"), h.get("ci_high"))
                    ci = f"[{it.lower}, {it.upper}]"
            df = "—" if h.get("df1") is None else _num(h["df1"], kind="df") + (
                "" if h.get("df2") is None else f", {_num(h['df2'], kind='df')}")
            eff = "—" if h.get("effect") is None else f"{h.get('effect_name', '')} = {_num(h['effect'])}"
            if h.get("effect") is not None and h.get("ci_low") is not None and h.get("ci_high") is not None \
                    and not numfmt.show_exact():
                eff = f"{h.get('effect_name', '')} = {it.estimate}"
            stat = "—" if h.get("statistic") is None else f"{h.get('statistic_name', '')} = {_num(h['statistic'])}"
            row = [use, _item(h["predictor_label"], h["predictor_label"]),
                   _item(S.METHODS.get(h["method"], h["method"]) or "—", h["method"]),
                   _item(h["status"] + (f": {h['failure']}" if h.get("failure") else ""), h["status"]),
                   _item(_num(h.get("n")), h.get("n")), _item(_num(h.get("n_missing")), h.get("n_missing")),
                   _item(eff, h.get("effect")), _item(ci, h.get("ci_low")), _item(stat, h.get("statistic")),
                   _item(df, h.get("df1")),
                   _item(p_display(h.get("p"), h.get("log10_p")), h.get("log10_p")),
                   _item(p_display(h.get("p_adj"), h.get("log10_p_adj")), h.get("log10_p_adj")),
                   _item("—" if h.get("log10_p_adj") is None else f"{h['log10_p_adj']:.4f}", h.get("log10_p_adj"))]
            row[3].setToolTip(h.get("diagnostics") or "")
            self.model.appendRow(row)
        self.table.resizeColumnsToContents()
        self.send_btn.setEnabled(self.model.rowCount() > 0 and not problems)
        self.send_btn.setToolTip("Record not consistent: " + "; ".join(problems) if problems else self.SEND_TIP)
        if problems:
            self.send_note.refuse("UI-SCREEN-SEND", "the stored screening record is not consistent: "
                                  + "; ".join(problems), self.send_btn)
        elif not self.model.rowCount():
            self.send_note.refuse("UI-SCREEN-SEND", "this result has no screened predictors to send", self.send_btn)
        else:
            self.send_note.allow(self.send_btn, description=self.SEND_TIP)

    def checked_predictors(self) -> list[str]:
        return [self.model.item(i, 0).data(Qt.UserRole) for i in range(self.model.rowCount())
                if self.model.item(i, 0).checkState() == Qt.Checked]

    def set_checked(self, names: list[str]) -> None:
        for i in range(self.model.rowCount()):
            it = self.model.item(i, 0)
            it.setCheckState(Qt.Checked if it.data(Qt.UserRole) in names else Qt.Unchecked)

    def _send(self) -> None:
        if not self._shown():           # EXT-A7-03: never a previous project's screening, whatever the button says
            return
        try:
            payload = S.transfer_payload(self.current, self.checked_predictors())
        except S.ScreeningError as e:
            QMessageBox.information(self, "Statistical screening", str(e))
            return
        self.state.send_to_discovery.emit(payload)
