"""Analysis Builder: pick an analysis, assign variables to roles, set options, run."""
from __future__ import annotations

import html
from typing import Any

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDoubleSpinBox, QFormLayout, QGroupBox, QHBoxLayout, QLabel, QLineEdit,
    QListWidget, QListWidgetItem, QMessageBox, QPushButton, QSpinBox, QSplitter,
    QTextBrowser, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget,
)

from ...analysis.builders import BY_KEY, SPECS
from ...analysis.framework import (
    KIND_LABELS, AnalysisInputError, AnalysisSpec, eligible, run_analysis, treatable, validate,
)
from ...analysis.measurement import TreatmentError, apply_treatments
from ...core.schema import AnalysisResult
from ..result_view import render
from ..widgets.layout import make_responsive, section_scroll
from ..state import AppState
from ..widgets.treatment_panel import TreatmentPanel
from ..widgets.variable_selector import VariableSelector
from .eda import CodeDialog
from ..widgets.searchable import make_searchable


def fmt_code(code) -> str:
    return str(int(code)) if isinstance(code, float) and code.is_integer() else str(code)


class SlotWidget(QWidget):
    """Variable chooser for one role: a combo (single) or the standard variable selector (multiple)."""
    changed = Signal()

    def __init__(self, slot, names: list[tuple[str, str]], ds=None):
        super().__init__()
        self.slot = slot
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        self.multi = slot.max > 1
        if self.multi:
            self.selector = VariableSelector(max_height=230)
            labels = dict(names)
            self.selector.set_variables(ds, [n for n, _ in names], keep=False,
                                        decorate=lambda n: labels[n][len(ds.var(n).display_name):] if ds else "")
            self.list = self.selector.list
            self.selector.changed.connect(self.changed.emit)
            lay.addWidget(self.selector)
        else:
            self.combo = make_searchable(QComboBox())
            self.combo.addItem("(none)" if slot.min == 0 else "— choose —", None)
            for name, display in names:
                self.combo.addItem(display, name)
            self.combo.currentIndexChanged.connect(lambda _i: self.changed.emit())
            lay.addWidget(self.combo)

    def values(self) -> list[str]:
        if self.multi:
            return self.selector.selected()
        v = self.combo.currentData()
        return [v] if v else []

    def apply_filter(self, text: str) -> None:
        if self.multi:
            self.selector.set_filter(text)


class AnalysisBuilderPage(QWidget):
    def __init__(self, state: AppState):
        super().__init__()
        self.state = state
        self.spec: AnalysisSpec | None = None
        self.slot_widgets: dict[str, SlotWidget] = {}
        self.option_widgets: dict[str, QWidget] = {}
        self.current: tuple[AnalysisResult, dict[str, bytes]] | None = None

        self.tree = QTreeWidget()
        self.tree.setHeaderHidden(True)
        families: dict[str, QTreeWidgetItem] = {}
        for spec in SPECS:
            fam = families.get(spec.family)
            if fam is None:
                fam = families[spec.family] = QTreeWidgetItem([spec.family])
                fam.setFlags(fam.flags() & ~Qt.ItemIsSelectable)
                self.tree.addTopLevelItem(fam)
            it = QTreeWidgetItem([spec.label])
            it.setData(0, Qt.UserRole, spec.key)
            it.setToolTip(0, spec.description)
            fam.addChild(it)
        self.tree.expandAll()
        self.tree.currentItemChanged.connect(self._select)
        # B-09: search the analyses (labels, descriptions, families, common synonyms)
        self.analysis_search = QLineEdit()
        self.analysis_search.setPlaceholderText("Search analyses (e.g. rank, count, equivalence, robust)…")
        self.analysis_search.setClearButtonEnabled(True)
        self.analysis_search.textChanged.connect(self._filter_analyses)

        self.form_host = QWidget()
        self.form_layout = QVBoxLayout(self.form_host)
        scroll = section_scroll(self.form_host)
        mid = QWidget()
        ml = QVBoxLayout(mid)
        self.filter = QLineEdit()
        self.filter.setPlaceholderText("Search all variable lists…")
        self.filter.textChanged.connect(self._apply_filter)
        ml.addWidget(self.filter)
        ml.addWidget(scroll, 1)
        row = QHBoxLayout()
        self.run_btn = QPushButton("Run analysis")
        self.run_btn.clicked.connect(self._run)
        self.code_btn = QPushButton("View Code")
        self.code_btn.setEnabled(False)
        self.code_btn.clicked.connect(lambda: self.current and CodeDialog(self.current[0], self, dataset=self.state.dataset).exec())
        self.copy_btn = QPushButton("Copy tables")
        self.copy_btn.setToolTip("Copy all result tables as tab-separated text (pastes as tables into Word or Excel)")
        self.copy_btn.clicked.connect(self._copy_tables)
        row.addWidget(self.run_btn)
        row.addWidget(self.code_btn)
        row.addWidget(self.copy_btn)
        ml.addLayout(row)

        right = QWidget()
        rl = QVBoxLayout(right)
        hist = QHBoxLayout()
        hist.addWidget(QLabel("Results history:"))
        self.history = QComboBox()
        self.history.activated.connect(self._show_history)
        hist.addWidget(self.history, 1)
        rl.addLayout(hist)
        self.output = QTextBrowser()
        self.output.setOpenLinks(False)
        rl.addWidget(self.output, 1)

        split = QSplitter()
        nav = QWidget()
        nl = QVBoxLayout(nav)
        nl.setContentsMargins(0, 0, 0, 0)
        nl.addWidget(self.analysis_search)
        nl.addWidget(self.tree, 1)
        split.addWidget(nav)
        split.addWidget(mid)
        split.addWidget(right)
        split.setSizes([230, 380, 760])
        lay = QVBoxLayout(self)
        t = QLabel("Analysis Builder")
        t.setObjectName("pageTitle")
        lay.addWidget(t)
        lay.addWidget(split, 1)

        state.project_changed.connect(self._reload)
        state.metadata_changed.connect(self._rebuild_form)
        state.result_added.connect(lambda _r: self._refresh_history())
        state.busy_changed.connect(lambda b: self.run_btn.setEnabled(not b))
        self._reload()

    # ---- form -------------------------------------------------------
    def _apply_filter(self, text: str) -> None:
        for w in self.slot_widgets.values():
            w.apply_filter(text)

    def _reload(self) -> None:
        self._rebuild_form()
        self._refresh_history()
        self.output.clear()
        self.current = None
        self.code_btn.setEnabled(False)

    SYNONYMS = {
        "nonparametric": "rank wilcoxon mann whitney kruskal friedman sign dunn kolmogorov",
        "non-parametric": "rank wilcoxon mann whitney kruskal friedman sign dunn kolmogorov",
        "count": "poisson negative binomial nb2 quasi", "rate": "poisson negative binomial nb2 quasi exposure",
        "robust": "hc3 heteroskedasticity sandwich", "proportion": "binomial mcnemar cochran",
        "equivalence": "tost noninferiority margin", "ci": "bootstrap interval", "bootstrap": "percentile bca",
        "spearman": "correlation", "kendall": "correlation", "pearson": "correlation", "ttest": "t-tests",
        "η²": "anova", "η": "anova", "eta": "anova", "ω²": "anova", "ω": "anova", "omega": "anova",
        "squared": "anova", "partial": "anova", "χ²": "chi", "χ": "chi", "effect": "anova t-tests", "size": "anova t-tests",
    }
    TOKEN = r"[a-z0-9²ηωχ-]+"       # AUD8-03: one tokenizer for the query and the analysis text

    @staticmethod
    def _normalize_query(text: str) -> str:
        import re

        text = re.sub(r"\bt[\s-]?tests?\b", "ttest", text.lower())          # "t test" / "t-test" -> the t-tests
        text = re.sub(r"\b(eta|omega|chi)(?=[2²])", lambda m: {"eta": "η", "omega": "ω", "chi": "χ"}[m[1]], text)
        return re.sub(r"([ηωχ])2\b", r"\1²", text)                           # "eta2" / "η2" -> "η²"

    def _filter_analyses(self, text: str) -> None:
        """Word-prefix matching (AUD4B-19: "sign" no longer matches "design"); synonyms expand a query word."""
        import re

        raw = re.findall(self.TOKEN, self._normalize_query(text))
        words = [w for w in raw if len(w) > 1] or raw       # one-letter words only count when they are all there is
        for i in range(self.tree.topLevelItemCount()):
            fam = self.tree.topLevelItem(i)
            any_shown = False
            for j in range(fam.childCount()):
                it = fam.child(j)
                spec = BY_KEY[it.data(0, Qt.UserRole)]
                hay = re.findall(self.TOKEN, " ".join([spec.label, spec.description, spec.family,
                                                           spec.key.replace("_", " ")]).lower())
                hit = lambda w: any(h.startswith(w) for h in hay)  # noqa: E731
                show = all(hit(w) or any(hit(t) for t in self.SYNONYMS.get(w, "").split()) for w in words)
                it.setHidden(not show)
                any_shown |= show
            fam.setHidden(not any_shown)
        power = any(w in ("power", "sample", "mde") for w in words)
        self.analysis_search.setToolTip("Power, sample size and minimum detectable effects: the Research Design page "
                                        "in the sidebar." if power else "")
        if power and hasattr(self.window(), "statusBar"):
            self.window().statusBar().showMessage("Power and sample size are planned in the Research Design page.", 6000)

    def _select(self, item: QTreeWidgetItem | None) -> None:
        key = item.data(0, Qt.UserRole) if item else None
        if key:
            self.spec = BY_KEY[key]
            self._rebuild_form()

    def _rebuild_form(self) -> None:
        old = {k: w.values() for k, w in self.slot_widgets.items()}
        while self.form_layout.count():
            w = self.form_layout.takeAt(0).widget()
            if w:
                w.setParent(None)  # detach now; deleteLater alone leaves it visible until the next loop
                w.deleteLater()
        self.slot_widgets, self.option_widgets = {}, {}
        ds = self.state.dataset
        if self.spec is None or ds is None:
            self.form_layout.addWidget(QLabel("Import a dataset and choose an analysis on the left."
                                              if ds is None else "Choose an analysis on the left."))
            self.form_layout.addStretch()
            return
        desc = QLabel(f"<b>{self.spec.label}</b><br>{self.spec.description}")
        desc.setWordWrap(True)
        self.form_layout.addWidget(desc)
        for slot in self.spec.slots:
            names = [(n, ds.var(n).display_name + ("  · categorical codes" if slot.kind == "continuous"
                                                   and treatable(ds, n) else ""))
                     for n in eligible(ds, slot, offer_treatment=True)]
            box = QGroupBox(f"{slot.label} — {KIND_LABELS[slot.kind]}"
                            + ("" if slot.max == 1 else f" ({slot.min}–{slot.max})"))
            bl = QVBoxLayout(box)
            w = SlotWidget(slot, names, ds)
            if slot.help:
                h = QLabel(slot.help)
                h.setWordWrap(True)
                h.setObjectName("hint")
                bl.addWidget(h)
            bl.addWidget(w)
            self.slot_widgets[slot.key] = w
            self._restore(w, old.get(slot.key, []))
            w.changed.connect(self._update_treatments)
            self.form_layout.addWidget(box)
        self.treatment_panel = TreatmentPanel()
        self.form_layout.addWidget(self.treatment_panel)
        self._update_treatments()
        if self.spec.options:
            box = QGroupBox("Options")
            form = QFormLayout(box)
            for o in self.spec.options:
                form.addRow(o.label, self._option_widget(o))
            self.form_layout.addWidget(box)
        self.preview = QLabel()
        self.preview.setTextFormat(Qt.RichText)
        self.preview.setWordWrap(True)
        self.preview.setVisible(self.spec.key == "assoc_2x2")
        from ...analysis.complexity import LIMITS

        self.complexity = QLabel()
        self.complexity.setObjectName("hint")
        self.complexity.setWordWrap(True)
        self.complexity.setVisible(self.spec.key in LIMITS)
        self.form_layout.addWidget(self.complexity)
        for w in self.slot_widgets.values():
            w.changed.connect(self._update_complexity)
        for o in self.spec.options:
            ow = self.option_widgets.get(o.key)
            sig = getattr(ow, "valueChanged", None) or getattr(ow, "currentIndexChanged", None)
            if sig is not None:
                sig.connect(lambda *_a: self._update_complexity())
        self._update_complexity()
        self.form_layout.addWidget(self.preview)
        for o in self.spec.options:
            if o.kind == "level":
                self._fill_levels(o)
                for s in (o.slot, *o.extra_slots):
                    self.slot_widgets[s].changed.connect(lambda o=o: self._fill_levels(o))
                self.option_widgets[o.key].currentIndexChanged.connect(lambda _i: self._update_preview())
        self._update_preview()
        self.form_layout.addStretch()
        make_responsive(self.form_host)
        for w in self.slot_widgets.values():
            w.apply_filter(self.filter.text())

    def _fill_levels(self, o) -> None:
        """Category choices for a 'level' option follow the variable chosen in its slot."""
        w = self.option_widgets[o.key]
        ds = self.state.dataset
        keep = w.currentData()
        w.blockSignals(True)
        w.clear()
        w.addItem("— choose —", None)
        from ...analysis.framework import level_pool

        pool = level_pool(o, {k: sw.values() for k, sw in self.slot_widgets.items()})
        if ds is not None and pool:
            seen = []
            for n in pool:
                for code in ds.levels(n)[:200]:
                    if code not in seen:
                        seen.append(code)
                        w.addItem(f"{fmt_code(code)} = {ds.level_label(n, code)}", code)
        idx = w.findData(keep) if keep is not None else -1
        w.setCurrentIndex(max(idx, 0))
        w.blockSignals(False)
        self._update_preview()

    def _update_complexity(self) -> None:
        """Distinct predictors, terms, coefficients, rows, residual df (and cells) before fitting (M §10)."""
        from ...analysis.complexity import LIMITS, describe, preflight

        if self.spec is None or self.spec.key not in LIMITS or not hasattr(self, "complexity") \
                or self.state.dataset is None:
            return
        vars_, opts = self._values()
        try:
            self.complexity.setText(describe(preflight(self.spec.key, self.state.dataset, vars_, opts)))
        except Exception:  # an incomplete selection must never break the form
            self.complexity.setText("")

    def _update_preview(self) -> None:
        if self.spec is None or self.spec.key != "assoc_2x2" or not hasattr(self, "preview"):
            return
        from ...analysis.builders import preview_2x2

        vars_, opts = self._values()
        tab = preview_2x2(self.state.dataset, vars_, opts) if self.state.dataset is not None else None
        if tab is None:
            self.preview.setText("<i>Choose both variables and all four categories to see the 2 × 2 table.</i>")
            return
        head = "".join(f"<th>{html.escape(c)}</th>" for c in [""] + list(tab.columns))
        rows = "".join("<tr><td><b>" + html.escape(str(i)) + "</b></td>"
                       + "".join(f"<td align='right'>{v:,}</td>" for v in r) + "</tr>"
                       for i, r in zip(tab.index, tab.to_numpy().tolist()))
        self.preview.setText("<b>2 × 2 table (complete cases)</b><table border='1' cellspacing='0' cellpadding='3'>"
                             f"<tr>{head}</tr>{rows}</table>")

    def _update_treatments(self) -> None:
        names = [n for w in self.slot_widgets.values() for n in w.values()]
        dep = self.slot_widgets.get("dependent")
        outcome = (dep.values() or [None])[0] if dep is not None else None
        self.treatment_panel.set_variables(self.state.dataset, names, outcome=outcome)

    @staticmethod
    def _restore(w: SlotWidget, values: list[str]) -> None:
        if w.multi:
            w.selector.set_selected([v for v in values if v in w.selector.names()])
        elif values:
            idx = w.combo.findData(values[0])
            if idx >= 0:
                w.combo.setCurrentIndex(idx)

    def _option_widget(self, o) -> QWidget:
        if o.kind == "level":
            w = QComboBox()
            w.addItem("— choose —", None)
        elif o.kind == "choice":
            w = QComboBox()
            for val, label in o.choices or []:
                w.addItem(label, val)
            w.setCurrentIndex(max(0, w.findData(o.default)))
        elif o.kind == "bool":
            w = QCheckBox()
            w.setChecked(bool(o.default))
        elif o.kind == "text":
            w = QLineEdit(str(o.default or ""))
        elif o.kind == "int":
            w = QSpinBox()
            w.setRange(int(o.min if o.min is not None else -10**6), int(o.max if o.max is not None else 10**6))
            w.setValue(int(o.default))
        else:
            w = QDoubleSpinBox()
            w.setDecimals(o.decimals)   # AUD3-02: raw-unit margins / reference values keep their precision
            w.setRange(o.min if o.min is not None else -1e9, o.max if o.max is not None else 1e9)
            w.setSingleStep(0.01 if (o.max or 2) <= 1 else 1)
            w.setValue(float(o.default))
        if o.help:
            w.setToolTip(o.help)
        self.option_widgets[o.key] = w
        return w

    def _values(self) -> tuple[dict[str, list[str]], dict[str, Any]]:
        vars_ = {k: w.values() for k, w in self.slot_widgets.items()}
        opts: dict[str, Any] = {}
        for k, w in self.option_widgets.items():
            if isinstance(w, QComboBox):
                opts[k] = w.currentData()
            elif isinstance(w, QCheckBox):
                opts[k] = w.isChecked()
            elif isinstance(w, QLineEdit):
                opts[k] = w.text()
            else:
                opts[k] = w.value()
        return vars_, opts

    # ---- run --------------------------------------------------------
    def _run(self) -> None:
        ds, spec = self.state.dataset, self.spec
        if ds is None or spec is None:
            return
        vars_, opts = self._values()
        treatments = self.treatment_panel.treatments()
        try:
            validate(spec, apply_treatments(ds, treatments), vars_, opts)
        except (AnalysisInputError, TreatmentError) as e:
            QMessageBox.information(self, spec.label, str(e))
            return
        self.output.setHtml("<p>Running in R…</p>")
        self.state.run_r(lambda s: run_analysis(s, ds, spec, vars_, opts, treatments=treatments),
                         self._done, self._error)

    def _done(self, out) -> None:
        result, artifacts = out
        self.state.add_result(result, artifacts)
        self._show(result, artifacts)

    def _show(self, result: AnalysisResult, artifacts: dict[str, bytes]) -> None:
        self.current = (result, artifacts)
        self.code_btn.setEnabled(True)
        render(self.output, result, artifacts)

    def _copy_tables(self) -> None:
        from PySide6.QtWidgets import QApplication

        from ...analysis.interpret import tables_tsv

        if self.current:
            QApplication.clipboard().setText(tables_tsv(self.current[0]))

    def _error(self, message: str) -> None:
        self.output.setHtml(f"<p style='color:#c62828'>{message}</p>")
        QMessageBox.warning(self, "Analysis failed", message)

    def _refresh_history(self) -> None:
        self.history.clear()
        p = self.state.project
        if p is None:
            return
        for r in reversed(p.results):
            if r.kind in BY_KEY:
                self.history.addItem(f"{r.created_at} — {r.title} [{r.status.value}]", r.id)

    def _show_history(self, index: int) -> None:
        p = self.state.project
        rid = self.history.itemData(index)
        if p is None or rid is None:
            return
        for r in p.results:
            if r.id == rid:
                self._show(r, p.artifacts)
                return
