"""v1.6.0 workstream V: Structured Model Discovery workspace (V01-V04).

Search a declared roster of structured mixed / longitudinal candidates (discovery.amd16), validate the selected
candidate or the whole selection pipeline with grouped / time-aware partitions and training-only preprocessing or
imputation (discovery.amd16_cv), and transfer a candidate to the structured builders after the user's confirmation.
Refused configurations show their stable id, reason and supported alternative; nothing is altered automatically.
Stale completions are dropped (isolation.bound)."""
from __future__ import annotations

import html
from typing import Any

from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QFormLayout, QGroupBox, QHBoxLayout, QLabel, QLineEdit, QMessageBox, QPushButton, QSpinBox,
    QSplitter, QTextBrowser, QVBoxLayout, QWidget,
)

from ...analysis import long_struct as LS
from ...core.refusals import Refused, lookup
from ...discovery import amd16 as A
from ...discovery import amd16_cv as CV
from ..isolation import STALE_NOTE, bound, capture, live
from ..result_view import render
from ..state import AppState
from ..widgets.layout import section_scroll
from ..widgets.refusal_note import RefusalNote
from ..widgets.variable_selector import VariableSelector

INTRO = ("Compare a declared roster of mixed / longitudinal models (random-effect structures, growth forms, residual "
         "covariance, Poisson / NB2 counts) fitted by the structured route on the same rows, ranked within one "
         "likelihood by AIC or BIC. Validate the choice with grouped (new subjects / clusters), time-ordered or "
         "crossed new-level partitions; preprocessing and imputation are learned on training parts only. A "
         "data-selected model is exploratory: no causal or confirmatory claim.")
RESIDUALS = [(None, "independent")] + [(k, v) for k, v in LS.STRUCTURES.items()]


def _nums(text: str) -> list[float]:
    out = []
    for t in text.replace(",", ";").split(";"):
        t = t.strip()
        if t:
            out.append(float(t))
    return out


def refusal_html(rec: dict[str, Any]) -> str:
    return (f"<h3>Refused [{html.escape(rec['id'])}]</h3><p>{html.escape(rec['reason'])}"
            + (f": {html.escape(rec['detail'])}" if rec.get("detail") else "")
            + f"</p><p><b>Supported alternative:</b> {html.escape(rec['alternative'])}</p><p>Nothing was computed.</p>")


class _Checks(QWidget):
    """A row of check boxes over (key, label) choices."""

    def __init__(self, choices, checked=()):
        super().__init__()
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        self.boxes = []
        for k, lab in choices:
            b = QCheckBox(lab)
            b.setChecked(k in checked)
            b.setProperty("key", k)
            lay.addWidget(b)
            self.boxes.append((k, b))
        lay.addStretch()

    def keys(self) -> list[Any]:
        return [k for k, b in self.boxes if b.isChecked()]

    def set_keys(self, keys) -> None:
        for k, b in self.boxes:
            b.setChecked(k in keys)


class StructuredDiscoveryPage(QWidget):
    def __init__(self, state: AppState):
        super().__init__()
        self.state = state
        self.search = None            # the last search result (AnalysisResult kind amd_structured_search)
        self.validation = None
        self._ctx = None
        left = QWidget()
        ll = QVBoxLayout(left)
        # ---- roster ----
        rbox = QGroupBox("Search roster")
        rf = QFormLayout(rbox)
        self.roster = QComboBox()
        for k, v in A.ROSTERS.items():
            self.roster.addItem(v, k)
        self.roster.currentIndexChanged.connect(self._roster_changed)
        self.outcome, self.subject, self.time = QComboBox(), QComboBox(), QComboBox()
        self.units = QLineEdit()
        self.units.setPlaceholderText("time units, e.g. weeks")
        self.covariates = VariableSelector(max_height=90)
        self.by = VariableSelector(max_height=70)
        self.families = _Checks([(f, f) for f in A.GUIDED_FAMILIES], ("gaussian",))
        self.forms = _Checks([(f, f) for f in ("linear", "quadratic", "piecewise")], ("linear",))
        self.knots = QLineEdit()
        self.knots.setPlaceholderText("piecewise knots, e.g. 3")
        self.random_growth = _Checks(list(A.GROWTH_RANDOM.items()), ("intercept",))
        self.random_guided = _Checks(list(A.GUIDED_RANDOM.items()), ("intercept",))
        self.slopes = VariableSelector(max_height=70)
        self.residuals = _Checks(RESIDUALS, (None,))
        self.method, self.rule = QComboBox(), QComboBox()
        for k in ("ML", "REML"):
            self.method.addItem(k, k)
        for k, v in A.RULES.items():
            self.rule.addItem(v, k)
        for w, n in ((self.roster, "Roster"), (self.outcome, "Outcome"), (self.subject, "Subject / cluster"),
                     (self.time, "Time"), (self.units, "Time units"), (self.covariates, "Covariates"),
                     (self.by, "Time-varying effect of"), (self.families, "Families"), (self.forms, "Growth forms"),
                     (self.knots, "Knots"), (self.random_growth, "Random parts"),
                     (self.random_guided, "Random structures"), (self.slopes, "Random slopes of"),
                     (self.residuals, "Residual covariance"), (self.method, "Estimation"),
                     (self.rule, "Selection rule")):
            w.setAccessibleName(n)
            rf.addRow(n, w)
        self.auto_simplify = QCheckBox("Simplify or drop terms of failing candidates automatically")
        self.auto_simplify.setEnabled(False)
        self.causal = QCheckBox("Report the selected model as causal / confirmatory")
        self.causal.setEnabled(False)
        rf.addRow(self.auto_simplify)
        rf.addRow(self.causal)
        self.search_btn = QPushButton("Run search")
        self.search_btn.clicked.connect(self._run_search)
        rf.addRow(self.search_btn)
        ll.addWidget(rbox)
        # ---- validation ----
        vbox = QGroupBox("Validation")
        vf = QFormLayout(vbox)
        self.target = QComboBox()
        for k, v in CV.TARGETS.items():
            self.target.addItem(v, k)
        self.pipeline = QComboBox()
        for k, v in CV.PIPELINES.items():
            self.pipeline.addItem(v, k)
        self.k, self.repeats, self.seed, self.candidate = QSpinBox(), QSpinBox(), QSpinBox(), QSpinBox()
        self.k.setRange(2, 50)
        self.k.setValue(5)
        self.repeats.setRange(1, 20)
        self.seed.setRange(1, 2_000_000_000)
        self.seed.setValue(20261215)
        self.candidate.setRange(0, 10_000)
        self.candidate.setSpecialValueText("selected by the search")
        self.origins = QLineEdit()
        self.origins.setPlaceholderText("forecast origins, e.g. 3; 4")
        self.cross_a, self.cross_b, self.scenario = QComboBox(), QComboBox(), QComboBox()
        for k, v in CV.SCENARIOS.items():
            self.scenario.addItem(v, k)
        self.scale = VariableSelector(max_height=70)
        self.fs_var = QComboBox()
        self.fs_items = VariableSelector(max_height=70)
        self.mi_targets = VariableSelector(max_height=70)
        self.mi_method, self.mi_m = QComboBox(), QSpinBox()
        for k in CV.MI_METHODS:
            self.mi_method.addItem(k, k)
        self.mi_m.setRange(1, 50)
        self.mi_m.setValue(5)
        for w, n in ((self.target, "Prediction target"), (self.pipeline, "Procedure"), (self.k, "Folds K"),
                     (self.repeats, "Repeats"), (self.seed, "Seed"), (self.candidate, "Candidate"),
                     (self.origins, "Forecast origins"), (self.cross_a, "Crossed factor A (new levels)"),
                     (self.cross_b, "Crossed factor B"), (self.scenario, "Crossed scenario"),
                     (self.scale, "Standardize inside parts"), (self.fs_var, "Factor-score variable"),
                     (self.fs_items, "Factor-score items"), (self.mi_targets, "Impute inside parts"),
                     (self.mi_method, "Imputation method"), (self.mi_m, "Imputations")):
            w.setAccessibleName(n)
            vf.addRow(n, w)
        self.survey = QCheckBox("Survey design / design weights")
        self.survey.setEnabled(False)
        self.rowsplit = QCheckBox("Row-level split of clustered rows")
        self.rowsplit.setEnabled(False)
        vf.addRow(self.survey)
        vf.addRow(self.rowsplit)
        self.val_btn = QPushButton("Run validation")
        self.val_btn.clicked.connect(self._run_validation)
        self.transfer_btn = QPushButton("Transfer the candidate to its builder…")
        self.transfer_btn.clicked.connect(self._transfer)
        vf.addRow(self.val_btn)
        vf.addRow(self.transfer_btn)
        ll.addWidget(vbox)
        self.note = RefusalNote("Structured Model Discovery")
        ll.addWidget(self.note)
        ll.addStretch()
        for rid, ctl in (("v01.amd.auto_alter", self.auto_simplify), ("v04.causal_claim", self.causal),
                         ("amd.validation.survey", self.survey), ("v02.cv.leakage", self.rowsplit)):
            self.note.refuse(rid, lookup(rid).reason, ctl, key=rid)
        self.output = QTextBrowser()
        split = QSplitter()
        split.addWidget(section_scroll(left, 460))
        split.addWidget(self.output)
        split.setSizes([480, 900])
        lay = QVBoxLayout(self)
        t = QLabel("Structured Model Discovery")
        t.setObjectName("pageTitle")
        lay.addWidget(t)
        intro = QLabel(INTRO)
        intro.setWordWrap(True)
        lay.addWidget(intro)
        lay.addWidget(split, 1)
        state.project_changed.connect(self._reload)
        state.project_changed.connect(self._clear)
        state.metadata_changed.connect(self._reload)
        state.busy_changed.connect(self._busy)
        self._reload()
        self._roster_changed()
        self._sync_actions()

    # ---- state ----------------------------------------------------------------------------------------------------
    def _busy(self, b: bool) -> None:
        self.search_btn.setEnabled(not b)
        self._sync_actions(b)

    def _sync_actions(self, busy: bool = False) -> None:
        have = self.search is not None and live(self.state, self._ctx)
        self.val_btn.setEnabled(have and not busy)
        self.transfer_btn.setEnabled(have and not busy)

    def _clear(self) -> None:
        self.search, self.validation, self._ctx = None, None, None
        self.output.clear()
        self._sync_actions()

    def _reload(self) -> None:
        ds = self.state.dataset
        names = list(ds.variables) if ds is not None else []
        for combo, none in ((self.outcome, False), (self.subject, False), (self.time, True), (self.cross_a, True),
                            (self.cross_b, True), (self.fs_var, True)):
            keep = combo.currentData()
            combo.clear()
            if none:
                combo.addItem("(none)", None)
            for n in names:
                combo.addItem(ds.var(n).display_name, n)
            combo.setCurrentIndex(max(0, combo.findData(keep)))
        for sel in (self.covariates, self.by, self.slopes, self.scale, self.fs_items, self.mi_targets):
            sel.set_variables(ds, names)

    def _roster_changed(self) -> None:
        growth = self.roster.currentData() == "growth"
        for w in (self.by, self.forms, self.knots, self.random_growth, self.residuals):
            w.setEnabled(growth)
        for w in (self.families, self.random_guided, self.slopes):
            w.setEnabled(not growth)

    # ---- spec -----------------------------------------------------------------------------------------------------
    def spec(self) -> A.SearchSpec:
        growth = self.roster.currentData() == "growth"
        y, s, t = self.outcome.currentData(), self.subject.currentData(), self.time.currentData()
        covs = [c for c in self.covariates.selected() if c not in (y, s, t)]
        return A.SearchSpec(
            roster=self.roster.currentData(), outcome=y, subject=s, time=t, units=self.units.text().strip(),
            covariates=tuple(covs), by=tuple(c for c in self.by.selected() if c not in (y, s, t)) if growth else (),
            families=("gaussian",) if growth else tuple(self.families.keys()),
            forms=tuple(self.forms.keys()) if growth else ("linear",), knots=tuple(_nums(self.knots.text())),
            random=tuple(self.random_growth.keys() if growth else self.random_guided.keys()),
            residuals=tuple(self.residuals.keys()) if growth else (None,),
            slopes=() if growth else tuple(self.slopes.selected()), method=self.method.currentData(),
            rule=self.rule.currentData())

    def validation_spec(self) -> CV.ValidationSpec:
        pre = [{"op": "zscore", "var": v} for v in self.scale.selected()]
        if self.fs_var.currentData():
            pre.append({"op": "factor_score", "var": self.fs_var.currentData(), "items": self.fs_items.selected()})
        mi = ({"targets": self.mi_targets.selected(), "method": self.mi_method.currentData(), "m": self.mi_m.value(),
               "maxit": 10, "seed": self.seed.value()} if self.mi_targets.selected() else None)
        return CV.ValidationSpec(target=self.target.currentData(), k=self.k.value(), repeats=self.repeats.value(),
                                 seed=self.seed.value(), origins=tuple(_nums(self.origins.text())),
                                 crossed_a=self.cross_a.currentData(), crossed_b=self.cross_b.currentData(),
                                 scenario=self.scenario.currentData(), pipeline=self.pipeline.currentData(),
                                 candidate=self.candidate.value() or None, preprocess=tuple(pre), mi=mi)

    def _refused(self, e: Refused, control: QWidget) -> None:
        self.output.setHtml(refusal_html(e.as_dict()))
        self.note.refuse(e.rid, e.reason + (f": {e.detail}" if e.detail else ""), control, key="last")

    def _error(self, msg: str) -> None:
        self.output.setHtml(f"<p style='color:#c62828'>{html.escape(msg)}</p>")

    # ---- actions --------------------------------------------------------------------------------------------------
    def _run_search(self) -> None:
        ds = self.state.dataset
        if ds is None:
            return
        self.note.allow(key="last")
        try:
            s = self.spec()
            A.check_roster(A.roster(ds, s), s)          # typed refusals of the comparison, before anything runs
        except Refused as e:
            self._refused(e, self.search_btn)
            return
        except (A.SearchInputError, ValueError) as e:
            self._error(str(e))
            return
        self.output.setHtml("<p>Fitting the roster in R…</p>")
        ctx = capture(self.state)
        stale = lambda: self.output.setHtml(f"<p>{STALE_NOTE}</p>")  # noqa: E731
        self.state.run_r(lambda ses: A.run_search(ses, ds, s),
                         bound(self.state, ctx, lambda o: self._search_done(o, ctx), stale),
                         bound(self.state, ctx, self._error, stale))

    def _search_done(self, out, ctx=None) -> None:
        result, artifacts = out
        self.state.add_result(result, artifacts)
        self.search, self._ctx = result, ctx if ctx is not None else capture(self.state)
        self.validation = None
        render(self.output, result, artifacts)
        self._sync_actions()

    def _run_validation(self) -> None:
        ds = self.state.dataset
        if ds is None or self.search is None or not live(self.state, self._ctx):
            return
        self.note.allow(key="last")
        try:
            v = self.validation_spec()
            models = CV.models_of(self.search, v)
            CV.check_config(ds, models, v, self.search.values["search"]["spec"]["rule"])
            u = CV.unit_frame(ds, models, v)
            CV.verify_parts(u, CV.partitions(u, v), v)
        except Refused as e:
            self._refused(e, self.val_btn)
            return
        except (CV.ValidationInputError, ValueError, KeyError) as e:
            self._error(str(e))
            return
        self.output.setHtml("<p>Refitting inside every training part in R…</p>")
        ctx = self._ctx
        search = self.search
        stale = lambda: self.output.setHtml(f"<p>{STALE_NOTE}</p>")  # noqa: E731
        self.state.run_r(lambda ses: CV.run_validation(ses, ds, search, v),
                         bound(self.state, ctx, self._validation_done, stale),
                         bound(self.state, ctx, self._error, stale))

    def _validation_done(self, out) -> None:
        result, artifacts = out
        self.state.add_result(result, artifacts)
        self.validation = result
        render(self.output, result, artifacts)

    def transfer_record(self) -> dict[str, Any]:
        idx = self.candidate.value() or None
        return A.transfer_record(self.search, idx)

    def _transfer(self) -> None:
        ds = self.state.dataset
        if ds is None or self.search is None or not live(self.state, self._ctx):
            return
        try:
            tr = self.transfer_record()
            m = A.check_transfer(tr, ds)
        except Refused as e:
            self._refused(e, self.transfer_btn)
            return
        target = A.builder_target(m)
        msg = (f"Load candidate {tr['candidate']} ({tr['label']}) into {target}?\n\nThe model is transferred exactly; "
               "this search and its results are kept unchanged. " + A.LIMITATIONS[0])
        if QMessageBox.question(self, "Transfer model", msg) != QMessageBox.Yes:
            return
        if not live(self.state, self._ctx):          # the project may have changed while the dialog was open
            return
        win = self.window()
        pages = getattr(win, "pages", {})
        if target not in pages:
            self._error(f"The {target} workspace is not available.")
            return
        self.transfer_to(pages[target], A.confirm(tr, True))
        from ..main_window import SECTIONS
        win.sidebar.setCurrentRow(SECTIONS.index(target))

    def transfer_to(self, page: Any, tr: dict[str, Any]) -> Any:
        """Load a CONFIRMED transfer record into a builder page (verified identical, else v04.hidden_fallback)."""
        try:
            m = A.load_into_builder(page, tr, self.state.dataset)
        except Refused as e:
            self._refused(e, self.transfer_btn)
            return None
        if hasattr(page, "output"):
            page.output.setHtml("<p>" + html.escape(A.provenance_text(tr)) + "</p>")
        return m
