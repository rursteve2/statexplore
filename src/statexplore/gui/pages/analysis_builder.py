"""Analysis Builder: pick an analysis, assign variables to roles, set options, run."""
from __future__ import annotations

import html
from typing import Any

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDoubleSpinBox, QFormLayout, QGroupBox, QHBoxLayout, QLabel, QLineEdit,
    QListWidget, QListWidgetItem, QMenu, QMessageBox, QPushButton, QSpinBox, QSplitter,
    QTextBrowser, QToolButton, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget,
)

from ...analysis.builders import BY_KEY, SPECS
from ...analysis.framework import (
    KIND_LABELS, AnalysisInputError, AnalysisSpec, eligible, run_analysis, treatable, validate,
)
from ...analysis.measurement import TreatmentError, apply_treatments
from ...core.schema import AnalysisResult, Status
from ..result_view import render
from ..widgets.layout import make_responsive, section_scroll
from ..state import AppState
from ..widgets.treatment_panel import TreatmentPanel
from ..widgets.variable_selector import VariableSelector
from .eda import CodeDialog
from ..preferences import BuilderPreferences, delete_draft, drafts, make_draft, save_draft
from ..widgets.result_actions import ResultActions, ResultTablesDialog
from ..widgets.searchable import make_searchable

# B-09 keyboard access: ONE table drives both the shortcuts and the help text, so the help cannot drift
KEYS = [
    ("Ctrl+K", "search", "Search the analyses (Enter opens the first match, Down moves into the list)"),
    ("Ctrl+Return", "run", "Run the analysis"),
    ("Esc", "cancel", "Cancel the running analysis (nothing is recorded for it)"),
    ("Ctrl+D", "favourite", "Add / remove the selected analysis from Favourites"),
    ("Ctrl+Shift+D", "save_draft", "Save the form as this analysis's draft (in the project; nothing runs)"),
    ("Ctrl+Shift+L", "load_draft", "Load this analysis's saved draft into the form"),
    ("Ctrl+T", "tables", "Open the result tables (sort, copy, export)"),
    ("Ctrl+Shift+C", "copy", "Copy all result tables"),
    ("Ctrl+Shift+R", "code", "View the R code of the result"),
    ("Ctrl+R", "report", "Open the teaching / reporting text of the result"),
    ("Ctrl+Shift+P", "plots", "Open the standard plots of the result (stored plot data; nothing is refitted)"),
    ("Ctrl+Shift+A", "compare", "Compare approaches (registered compatible methods) for the result"),
    ("Ctrl+Shift+N", "navigation", "Hide / show the analysis list"),
    ("F1", "keys", "Show these keyboard shortcuts"),
]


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
        self.prefs = BuilderPreferences(state.settings, set(BY_KEY))
        self._task: Any = None                    # its R task (for this page's own Cancel)
        self._pending: object | None = None      # token of the run this page is waiting for (B-09: no stale updates)

        self.tree = QTreeWidget()
        self.tree.setHeaderHidden(True)
        self.tree.setAccessibleName("Analyses")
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
        self.tree.setContextMenuPolicy(Qt.CustomContextMenu)
        self.tree.customContextMenuRequested.connect(self._tree_menu)
        # B-09: search the analyses (labels, descriptions, families, common synonyms)
        self.analysis_search = QLineEdit()
        self.analysis_search.setPlaceholderText("Search analyses (e.g. rank, count, equivalence, robust)…")
        self.analysis_search.setClearButtonEnabled(True)
        self.analysis_search.setAccessibleName("Search analyses")
        self.analysis_search.textChanged.connect(self._filter_analyses)
        self.analysis_search.returnPressed.connect(self._open_first_match)
        QShortcut(QKeySequence(Qt.Key_Down), self.analysis_search, activated=self._focus_tree,
                  context=Qt.WidgetShortcut)
        # B-09: favourites and recently run analyses (user preferences; never part of a result)
        self.quick = QComboBox()
        self.quick.setAccessibleName("Favourite and recent analyses")
        self.quick.activated.connect(self._quick_open)
        self.fav_btn = QToolButton()
        self.fav_btn.setText("☆")
        self.fav_btn.setAccessibleName("Favourite")
        self.fav_btn.clicked.connect(lambda *_: self._toggle_favourite())   # EXT-A6-01 class: never pass `checked`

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
        drafts_row = QHBoxLayout()
        self.save_draft_btn = QPushButton("Save draft")
        self.save_draft_btn.clicked.connect(self._save_draft)
        self.load_draft_btn = QPushButton("Load draft")
        self.load_draft_btn.clicked.connect(self._load_draft)
        self.draft_note = QLabel("")
        self.draft_note.setObjectName("hint")
        self.draft_note.setWordWrap(True)
        drafts_row.addWidget(self.save_draft_btn)
        drafts_row.addWidget(self.load_draft_btn)
        drafts_row.addWidget(self.draft_note, 1)
        ml.addLayout(drafts_row)
        row = QHBoxLayout()
        self.run_btn = QPushButton("Run analysis")
        self.run_btn.clicked.connect(self._run)
        self.cancel_btn = QPushButton("Cancel")
        self.cancel_btn.setEnabled(False)
        self.cancel_btn.setToolTip("Stop the running analysis; nothing is recorded for it (Esc)")
        self.cancel_btn.clicked.connect(self._cancel)
        row.addWidget(self.run_btn)
        row.addWidget(self.cancel_btn)
        ml.addLayout(row)
        # B-09: one action row with explicit disabled reasons (code_btn / copy_btn keep their names: the ATA seam)
        self.actions = ResultActions()
        self.code_btn = self.actions.add("code", "View Code", "The exact R code of this result (and an educational "
                                         "view); Find, Copy, .R export", self._view_code)
        self.copy_btn = self.actions.add("copy", "Copy tables", "Copy all result tables as tab-separated text (pastes "
                                         "as tables into Word or Excel)", self._copy_tables)
        self.tables_btn = self.actions.add("tables", "Tables…", "Sort, copy and export the result tables (stored "
                                           "values, not the rounded display)", self._open_tables)
        self.report_btn = self.actions.add("report", "Report…", "Teaching and reporting text (beginner / intermediate "
                                           "/ advanced; Methods, Results, Interpretation, Limitations), offline and "
                                           "deterministic", self._open_report)
        self.plots_btn = self.actions.add("plots", "Plots…", "Standard plots drawn from the plot data stored with "
                                          "this fit (raw vs fitted, intervals, scale); no refit", self._open_plots)
        self.compare_btn = self.actions.add("compare", "Compare approaches…", "Fit the registered compatible "
                                            "approaches again (common sample by default) and show them side by side; "
                                            "the original result is kept", self._compare)
        # v1.5 Teaching Studio 2.0: the lesson of the shown stored result (no refit); without a result, the method lesson
        from ..teach_link import LEARN_HELP, LEARN_LABEL, learn_button, result_request

        self.learn_btn = learn_button(self, "Analysis Builder", lambda: result_request(
            self, "Analysis Builder", self.current[0] if self.current else None), [], "concept.method_choice")
        self.actions.add("learn", LEARN_LABEL, LEARN_HELP, lambda: None, button=self.learn_btn)
        ml.addWidget(self.actions)

        right = QWidget()
        rl = QVBoxLayout(right)
        hist = QHBoxLayout()
        hist.addWidget(QLabel("Results history:"))
        self.history = QComboBox()
        self.history.setAccessibleName("Results history")
        self.history.activated.connect(self._show_history)
        hist.addWidget(self.history, 1)
        self.history_order = QComboBox()
        self.history_order.setAccessibleName("Sort results history")
        for label, key in (("Newest first", "newest"), ("Oldest first", "oldest"), ("By analysis", "analysis"),
                           ("By status", "status")):
            self.history_order.addItem(label, key)
        self.history_order.currentIndexChanged.connect(lambda _i: self._refresh_history())
        hist.addWidget(self.history_order)
        rl.addLayout(hist)
        self.output = QTextBrowser()
        self.output.setOpenLinks(False)
        self.output.setAccessibleName("Result")
        rl.addWidget(self.output, 1)

        self.split = split = QSplitter()
        nav = QWidget()
        nl = QVBoxLayout(nav)
        nl.setContentsMargins(0, 0, 0, 0)
        qrow = QHBoxLayout()
        qrow.addWidget(self.quick, 1)
        qrow.addWidget(self.fav_btn)
        nl.addLayout(qrow)
        nl.addWidget(self.analysis_search)
        nl.addWidget(self.tree, 1)
        split.addWidget(nav)
        split.addWidget(mid)
        split.addWidget(right)
        split.setCollapsible(0, True)
        split.setSizes([230, 380, 760])
        lay = QVBoxLayout(self)
        top = QHBoxLayout()
        t = QLabel("Analysis Builder")
        t.setObjectName("pageTitle")
        top.addWidget(t)
        top.addStretch()
        self.nav_btn = QPushButton("Hide analysis list")
        self.nav_btn.setToolTip("Collapse / expand the analysis list (Ctrl+Shift+N); drag the divider to resize")
        self.nav_btn.clicked.connect(self._toggle_navigation)
        keys_btn = QPushButton("Keyboard shortcuts (F1)")
        keys_btn.clicked.connect(self._show_keys)
        top.addWidget(self.nav_btn)
        top.addWidget(keys_btn)
        lay.addLayout(top)
        lay.addWidget(split, 1)
        self.status_note = QLabel("")
        self.status_note.setObjectName("hint")
        self.status_note.setWordWrap(True)
        lay.addWidget(self.status_note)
        self._shortcuts: dict[str, QShortcut] = {}
        handlers = {"search": self._focus_search, "run": self._run, "cancel": self._cancel,
                    "favourite": self._toggle_favourite, "save_draft": self._save_draft, "load_draft": self._load_draft,
                    "tables": self._open_tables, "copy": self._copy_tables, "code": self._view_code,
                    "report": self._open_report, "compare": self._compare, "plots": self._open_plots,
                    "navigation": self._toggle_navigation, "keys": self._show_keys}
        for seq, key, _text in KEYS:
            sc = QShortcut(QKeySequence(seq), self, context=Qt.WidgetWithChildrenShortcut)
            sc.activated.connect(handlers[key])
            self._shortcuts[key] = sc

        state.project_changed.connect(self._reload)
        state.metadata_changed.connect(self._rebuild_form)
        state.metadata_changed.connect(self._mark_out_of_date)
        state.result_added.connect(lambda _r: self._refresh_history())
        state.busy_changed.connect(lambda b: self.run_btn.setEnabled(not b))
        self._reload()
        self._refresh_quick()

    # ---- form -------------------------------------------------------
    def _apply_filter(self, text: str) -> None:
        for w in self.slot_widgets.values():
            w.apply_filter(text)

    def _reload(self) -> None:
        if self._pending is not None:        # B-09: a run of the previous project can no longer reach this page
            self._pending = None
            self.cancel_btn.setEnabled(False)
        from ..isolation import close_dialogs   # EXT-A7-03: result windows of the previous project are closed

        close_dialogs(*(getattr(self, n, None) for n in ("tables_dialog", "plots_dialog", "report_dialog")))
        self.tables_dialog = self.plots_dialog = self.report_dialog = None
        self._rebuild_form()
        self._refresh_history()
        self.output.clear()
        self.current = None
        self._update_actions()
        self._sync_drafts()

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
            self._sync_favourite_button()
            self._sync_drafts()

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
        if ds is None or spec is None or not self.run_btn.isEnabled():
            return
        if self._pending is not None:      # B-09: a repeated Run (double click, held shortcut) never starts a 2nd fit
            return
        vars_, opts = self._values()
        treatments = self.treatment_panel.treatments()
        try:
            validate(spec, apply_treatments(ds, treatments), vars_, opts)
        except (AnalysisInputError, TreatmentError) as e:
            QMessageBox.information(self, spec.label, str(e))
            return
        self.output.setHtml("<p>Running in R…</p>")
        token = self._pending = object()
        project = self.state.project
        self.cancel_btn.setEnabled(True)
        self.prefs.add_recent(spec.key)
        self._refresh_quick()
        self._task = self.state.run_r(lambda s: run_analysis(s, ds, spec, vars_, opts, treatments=treatments),
                                      lambda out: self._done(out, token, project), lambda msg: self._error(msg, token))

    def _finish(self, token: object) -> bool:
        """True when `token` is the run this page is waiting for (then it is no longer pending). A late answer of a
        run that was superseded (project closed / replaced) is not shown and not recorded (B-09)."""
        if token is not self._pending:
            return False
        self._pending = None
        self.cancel_btn.setEnabled(False)
        return True

    def _done(self, out, token: object = None, project=None) -> None:
        result, artifacts = out
        if token is not None and not self._finish(token):
            self.status_note.setText("A result arrived after its project was closed; it was not added to the current "
                                     "project.")      # EXT-A7-03: no title / variable names of the closed project
            return
        if project is not None and project is not self.state.project:   # defensive: never record into another project
            return
        self.state.add_result(result, artifacts)
        self._show(result, artifacts)

    def _cancel(self) -> None:
        if self._pending is not None:
            self.status_note.setText("Cancelling…")
            self.state.cancel_r(self._task)         # this page's run only

    def _show(self, result: AnalysisResult, artifacts: dict[str, bytes]) -> None:
        self.current = (result, artifacts)
        render(self.output, result, artifacts)
        self._update_actions()
        p = self.state.project
        info = p.typed_unavailable(result) if p is not None else None
        # AUD21-02: one neutral wording for every cause, in the session and after reopening; the cause is named (a
        # program defect is marked so it is never hidden - ATA-X14-F01 - but never worded as the result's failure)
        if info:
            span = self._DEFECT_SPAN if info["cause"] == "program_defect" else self._REFUSAL_SPAN
            self.status_note.setText(f"{span}{html.escape(info['text'])}</span>")
        elif self.status_note.text().startswith((self.TYPED_DEFECT_MARK, self.TYPED_REFUSAL_MARK)):
            self.status_note.setText("")        # that note belonged to another result
        self._mark_out_of_date()

    OUT_OF_DATE = "<span style='color:#8a5300'>This result is out of date: "

    def _mark_out_of_date(self) -> None:
        """v1.9.0: the result on screen stays readable; the note says why it no longer describes the data (core.data_used)."""
        why = self.out_of_date()
        if why:
            self.status_note.setText(f"{self.OUT_OF_DATE}{html.escape(why)}. Its copy and export commands are off.</span>")
        elif self.status_note.text().startswith(self.OUT_OF_DATE):
            self.status_note.setText("")

    def out_of_date(self) -> str:
        return self._why_out_of_date(self.current[0])() if self.current else ""

    def _why_out_of_date(self, res):
        """A function that gives the reason at the moment it is called ("" = current), also for the windows opened from this page."""
        from ...core.data_used import out_of_date

        return lambda: out_of_date(res, self.state.dataset) if self.state.project is not None else ""

    _DEFECT_SPAN, _REFUSAL_SPAN = "<span style='color:#8a5300'>", "<span style='color:#555'>"
    TYPED_DEFECT_MARK = _DEFECT_SPAN + "Typed record unavailable"
    TYPED_REFUSAL_MARK = _REFUSAL_SPAN + "Typed record unavailable"

    def _update_actions(self) -> None:
        """B-09: every result action is either available or disabled with its reason."""
        cur = self.current[0] if self.current else None
        none = "no result yet: run an analysis or pick one from the results history"
        self.actions.set_state("code", cur is not None, none, "UI-RESULT-EMPTY")
        if cur is None:
            for k in ("copy", "tables", "report", "compare", "plots"):
                self.actions.set_state(k, False, none, "UI-RESULT-EMPTY")
            return
        self.actions.set_state("report", True)
        from ...analysis import plots as std

        ok = std.has_panels(cur)              # lazy: panels are built only when the Plots window opens
        self.actions.set_state("plots", ok, "" if ok else "; ".join(std.unavailable(cur)) or "no plot data",
                               "UI-RESULT-PLOTS")
        from ...analysis.approaches import refusal as compare_refusal

        why = (f"the result did not complete (status {cur.status.value.upper()})"
               if cur.status not in (Status.OK, Status.WARNING) else compare_refusal(cur.kind, cur.inputs.get("options")))
        if cur.kind == "approach_comparison":
            why = "this is already a comparison; open its source result to compare again"
        self.actions.set_state("compare", not why, why, "UI-RESULT-COMPARE")
        no_tables = f"this result has no tables (status {cur.status.value.upper()})"
        self.actions.set_state("copy", bool(cur.tables), no_tables, "UI-RESULT-TABLES")
        self.actions.set_state("tables", bool(cur.tables), no_tables, "UI-RESULT-TABLES")

    def _view_code(self) -> None:
        if self.current and self.code_btn.isEnabled():
            self.code_dialog = CodeDialog(self.current[0], self, dataset=self.state.dataset, project=self.state.project)
            self.code_dialog.exec()

    def _open_tables(self) -> None:
        if self.current and self.tables_btn.isEnabled():
            self.tables_dialog = ResultTablesDialog(self.current[0], self)
            self.tables_dialog.out_of_date = self._why_out_of_date(self.current[0])
            self.tables_dialog.show()

    STALE_COMPARE = ("Compare approaches was not started: the project or its data changed while the dialog was open "
                     "(the result it was opened for is not the open project's current state). Nothing was fitted or "
                     "added; open the result again and choose Compare approaches if you still want the comparison.")

    def _compare(self) -> None:
        """B-03: plan the explicit refits (pure Python, refused before R when impossible), then fit them in R."""
        if not (self.current and self.compare_btn.isEnabled()) or self._pending is not None:
            return
        from ..widgets.compare_view import CompareDialog

        src = self.current[0]
        # beta.2 AUD-01: the request (source result, project, data / metadata revision) is bound BEFORE the modal
        # dialog; a background completion inside its event loop (an import replacing the project, a data change) makes
        # it stale, and a stale request is refused - never planned or fitted on the data now open
        ctx = self.state.context()
        dlg = CompareDialog(src, self)
        self.compare_dialog = dlg
        if dlg.exec() != CompareDialog.Accepted:
            return
        self.start_comparison(src, dlg.keys(), dlg.mode(), ctx=ctx)

    def start_comparison(self, src: AnalysisResult, keys, mode: str, ctx=None) -> bool:
        """Plan and submit the comparison of `src`. `ctx` (beta.2 AUD-01) is the project context the request was made
        in: the comparison runs only while that exact project and data / metadata revision are open and `src` is still
        the shown result; otherwise nothing is planned, submitted or added."""
        from ...analysis import compare_approaches as ca

        if self._pending is not None:        # B-09: one submission at a time
            return False
        if ctx is not None and (not self.state.is_current(ctx, data=True) or self.current is None
                                or self.current[0] is not src):
            self.status_note.setText(self.STALE_COMPARE)
            return False
        try:
            plan = ca.plan(src, self.state.dataset, keys, mode)
        except ca.CompareError as e:
            QMessageBox.information(self, "Compare approaches", str(e))
            return False
        self.output.setHtml("<p>Fitting the approaches in R…</p>")
        token = self._pending = object()
        project = self.state.project
        run_ctx = self.state.context()
        self.cancel_btn.setEnabled(True)
        self._task = self.state.run_r(lambda s: ca.run(s, plan),
                                      lambda out: self._compared(out, token, project, run_ctx),
                                      lambda msg: self._error(msg, token))
        return True

    def _compared(self, out, token: object, project, ctx=None) -> None:
        from ..isolation import live

        if not self._finish(token) or project is not self.state.project or (ctx is not None and not live(self.state, ctx)):
            self.status_note.setText("A comparison arrived after its project was closed; it was not added.")
            return
        for res, art in out:          # every fit is its own result; the comparison comes last
            self.state.add_result(res, art)
        self._show(*out[-1])

    def _open_plots(self) -> None:
        if not (self.current and self.plots_btn.isEnabled()):
            return
        from ..widgets.plot_view import PlotsDialog

        self.plots_dialog = PlotsDialog(self.current[0], self, on_studio=self.state.show_in_studio.emit)    # lazy: built only when asked for
        self.plots_dialog.show()

    def _open_report(self) -> None:
        if not (self.current and self.report_btn.isEnabled()):
            return
        from ..widgets.report_view import ReportDialog

        res = self.current[0]
        typed = self.state.project.typed_record(res)[0] if self.state.project is not None else None
        self.report_dialog = ReportDialog(res, self, typed=typed, dataset=self.state.dataset,
                                          settings=self.state.settings)
        self.report_dialog.out_of_date = self._why_out_of_date(res)
        self.report_dialog.show()

    def _copy_tables(self) -> None:
        from PySide6.QtWidgets import QApplication

        from ...analysis.interpret import tables_tsv

        if self.current and self.copy_btn.isEnabled():     # A08: Ctrl+Shift+C never runs a refused (disabled) action
            if self._why_out_of_date(self.current[0])():
                self._mark_out_of_date()                   # the note gives the reason; nothing is copied
                return
            QApplication.clipboard().setText(tables_tsv(self.current[0]))
            self.status_note.setText(f"Copied {len(self.current[0].tables)} table(s) of '{self.current[0].title}'.")

    def _error(self, message: str, token: object = None) -> None:
        if token is not None and not self._finish(token):
            return                               # a superseded run's failure is not shown over the current page
        self.status_note.setText("")
        self.output.setHtml(f"<p style='color:#c62828'>{html.escape(message)}</p>")
        if message.startswith("Cancelled by the user"):
            return                               # the user asked for it: no modal dialog
        QMessageBox.warning(self, "Analysis failed", message)

    HISTORY_ORDERS = {
        "newest": lambda rs: list(reversed(rs)),
        "oldest": lambda rs: list(rs),
        "analysis": lambda rs: sorted(rs, key=lambda r: (r.title.casefold(), r.created_at)),
        "status": lambda rs: sorted(rs, key=lambda r: (["failed", "invalid", "cancelled", "warning", "ok"].index(
            r.status.value) if r.status.value in ("failed", "invalid", "cancelled", "warning", "ok") else 9,
            r.created_at)),
    }

    def _refresh_history(self) -> None:
        keep = self.history.currentData()
        self.history.clear()
        p = self.state.project
        if p is None:
            return
        rows = [r for r in p.results if r.kind in BY_KEY or r.kind == "approach_comparison"]
        for r in self.HISTORY_ORDERS[self.history_order.currentData() or "newest"](rows):
            self.history.addItem(f"{r.created_at} — {r.title} [{r.status.value}]", r.id)
        if keep is not None and self.history.findData(keep) >= 0:
            self.history.setCurrentIndex(self.history.findData(keep))

    def _show_history(self, index: int) -> None:
        p = self.state.project
        rid = self.history.itemData(index)
        if p is None or rid is None:
            return
        for r in p.results:
            if r.id == rid:
                self._show(r, p.artifacts)
                return

    # ---- navigation, favourites, recents, drafts (B-09) ---------------
    def _focus_search(self) -> None:
        self.analysis_search.setFocus()
        self.analysis_search.selectAll()

    def _focus_tree(self) -> None:
        self.tree.setFocus()
        if self.tree.currentItem() is None or self.tree.currentItem().isHidden():
            first = self._visible_items()
            if first:
                self.tree.setCurrentItem(first[0])

    def _visible_items(self) -> list[QTreeWidgetItem]:
        out = []
        for i in range(self.tree.topLevelItemCount()):
            fam = self.tree.topLevelItem(i)
            if not fam.isHidden():
                out += [fam.child(j) for j in range(fam.childCount()) if not fam.child(j).isHidden()]
        return out

    def _open_first_match(self) -> None:
        items = self._visible_items()
        if items:
            self.tree.setCurrentItem(items[0])
            self.tree.setFocus()

    def _item(self, key: str) -> QTreeWidgetItem | None:
        for i in range(self.tree.topLevelItemCount()):
            fam = self.tree.topLevelItem(i)
            for j in range(fam.childCount()):
                if fam.child(j).data(0, Qt.UserRole) == key:
                    return fam.child(j)
        return None

    def select_analysis(self, key: str) -> bool:
        it = self._item(key)
        if it is None:
            return False
        if it.isHidden():
            self.analysis_search.clear()
        self.tree.setCurrentItem(it)
        return True

    def _quick_open(self, index: int) -> None:
        key = self.quick.itemData(index)
        if key:
            self.select_analysis(key)
        self.quick.setCurrentIndex(0)

    def _refresh_quick(self) -> None:
        favs, recents = self.prefs.favourites(), self.prefs.recents()
        self.quick.blockSignals(True)
        self.quick.clear()
        self.quick.addItem("Favourites and recent analyses…" if favs or recents else
                           "No favourites or recent analyses yet (Ctrl+D adds a favourite)", None)
        for k in favs:
            self.quick.addItem(f"★ {BY_KEY[k].label}", k)
        for k in recents:
            self.quick.addItem(f"Recent: {BY_KEY[k].label}", k)
        self.quick.setCurrentIndex(0)
        self.quick.blockSignals(False)
        fav = set(self.prefs.favourites())
        for i in range(self.tree.topLevelItemCount()):
            fam = self.tree.topLevelItem(i)
            for j in range(fam.childCount()):
                it = fam.child(j)
                label = BY_KEY[it.data(0, Qt.UserRole)].label
                it.setText(0, f"★ {label}" if it.data(0, Qt.UserRole) in fav else label)
        self._sync_favourite_button()

    def _sync_favourite_button(self) -> None:
        on = self.spec is not None and self.prefs.is_favourite(self.spec.key)
        self.fav_btn.setText("★" if on else "☆")
        self.fav_btn.setEnabled(self.spec is not None)
        self.fav_btn.setToolTip("Choose an analysis first" if self.spec is None else
                                ("Remove from Favourites (Ctrl+D)" if on else "Add to Favourites (Ctrl+D)"))

    def _toggle_favourite(self, key: str | None = None) -> None:
        key = key or (self.spec.key if self.spec else None)
        if key:
            self.prefs.toggle_favourite(key)
            self._refresh_quick()

    def _tree_menu(self, pos) -> None:
        it = self.tree.itemAt(pos)
        key = it.data(0, Qt.UserRole) if it else None
        if not key:
            return
        menu = QMenu(self)
        act = menu.addAction("Remove from Favourites" if self.prefs.is_favourite(key) else "Add to Favourites")
        act.triggered.connect(lambda: self._toggle_favourite(key))
        menu.popup(self.tree.viewport().mapToGlobal(pos))

    def _toggle_navigation(self) -> None:
        sizes = self.split.sizes()
        if sizes[0] > 0:
            self._nav_width = sizes[0]
            self.split.setSizes([0, sizes[1], sizes[2] + sizes[0]])
            self.nav_btn.setText("Show analysis list")
        else:
            w = getattr(self, "_nav_width", 230) or 230
            self.split.setSizes([w, sizes[1], max(sizes[2] - w, 200)])
            self.nav_btn.setText("Hide analysis list")

    def _show_keys(self) -> None:
        rows = "".join(f"<tr><td><b>{html.escape(k)}</b></td><td>{html.escape(t)}</td></tr>" for k, _a, t in KEYS)
        box = QMessageBox(QMessageBox.Information, "Analysis Builder — keyboard",
                          f"<table cellpadding='3'>{rows}</table><p>Tab / Shift+Tab move between controls; arrow keys "
                          "move in lists; Space toggles a check box.</p>", QMessageBox.Close, self)
        box.setTextFormat(Qt.RichText)
        self.keys_box = box
        box.open()

    def _sync_drafts(self) -> None:
        if self.spec is None or self.state.project is None:
            why = "import a dataset first" if self.state.project is None else "choose an analysis first"
            for b in (self.save_draft_btn, self.load_draft_btn):
                b.setEnabled(False)
                b.setToolTip(f"Unavailable: {why}")
            self.draft_note.setText("")
            return
        self.save_draft_btn.setEnabled(True)
        self.save_draft_btn.setToolTip("Keep this form (roles, options, treatments) as a draft in the project "
                                       "(Ctrl+Shift+D). Nothing is run; saving the project keeps it.")
        d = drafts(self.state.project).get(self.spec.key)
        self.load_draft_btn.setEnabled(d is not None)
        self.load_draft_btn.setToolTip(f"Restore the draft saved {d['saved_at']} (Ctrl+Shift+L)" if d else
                                       f"Unavailable: no saved draft for {self.spec.label} in this project")
        self.draft_note.setText(f"Draft saved {d['saved_at']}" if d else "")

    def _save_draft(self) -> None:
        if self.spec is None or self.state.project is None:
            return
        vars_, opts = self._values()
        tr = [t.to_dict() for t in self.treatment_panel.treatments()]
        save_draft(self.state.project, make_draft(self.spec.key, vars_, opts, tr))
        self.state.dirty = True
        self._sync_drafts()

    def _load_draft(self) -> list[str]:
        """Restore the saved draft into the form (roles, options, treatments). Variables or options that no longer
        fit are left unset and named; the form is validated again on Run like any typed form."""
        if self.spec is None or self.state.project is None:
            return []
        d = drafts(self.state.project).get(self.spec.key)
        if d is None:
            return []
        skipped: list[str] = []
        for slot, names in (d.get("variables") or {}).items():
            w = self.slot_widgets.get(slot)
            if w is None:
                skipped.append(f"role {slot}")
                continue
            ok = [n for n in names if (n in w.selector.names() if w.multi else w.combo.findData(n) >= 0)]
            skipped += [f"{slot}: {n}" for n in names if n not in ok]
            if w.multi:
                w.selector.set_selected(ok)
            elif ok:
                w.combo.setCurrentIndex(w.combo.findData(ok[0]))
            else:
                w.combo.setCurrentIndex(0)
        for o in self.spec.options:     # level choices follow the restored variables
            if o.kind == "level":
                self._fill_levels(o)
        for k, v in (d.get("options") or {}).items():
            w = self.option_widgets.get(k)
            if w is None:
                skipped.append(f"option {k}")
            elif isinstance(w, QComboBox):
                i = w.findData(v)
                if i < 0:
                    skipped.append(f"option {k} = {v}")
                else:
                    w.setCurrentIndex(i)
            elif isinstance(w, QCheckBox):
                w.setChecked(bool(v))
            elif isinstance(w, QLineEdit):
                w.setText(str(v))
            else:
                try:
                    w.setValue(v)
                except TypeError:
                    skipped.append(f"option {k} = {v}")
        if d.get("treatments"):
            self.treatment_panel.load_treatments(d["treatments"])
            missing = {t["variable"] for t in d["treatments"]} - set(self.treatment_panel.treated())
            skipped += [f"treatment of {n}" for n in sorted(missing)]
        self.draft_note.setText(f"Draft of {d['saved_at']} loaded" + (
            "; not restored (no longer available): " + ", ".join(skipped) if skipped else "."))
        return skipped
