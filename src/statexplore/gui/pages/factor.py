"""v1.6.0 Factor Analysis workspace (workstream D): F01-F09.

Steps (tabs): matrix & suitability (F03 / F04), number of factors (F05 / F06), PCA (F01), EFA (F02 / F07 / F08) and
compare & select (F09). Every refused configuration shows its stable id, reason and supported alternative and nothing
is computed. Results are ordinary AnalysisResults added to the project (exact numbers, recorded script); the page
captures the project context at request time and drops stale completions (isolation.bound). The factor count,
extraction, rotation and items are always the user's explicit choices; nothing is deleted or selected automatically.
"""
from __future__ import annotations

import html
from typing import Any

from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDoubleSpinBox, QFormLayout, QGroupBox, QHBoxLayout, QLabel, QLineEdit, QListWidget,
    QListWidgetItem, QPushButton, QSpinBox, QSplitter, QTableWidget, QTableWidgetItem, QTabWidget, QTextBrowser,
    QVBoxLayout, QWidget,
)
from PySide6.QtCore import Qt

from ...analysis import factor as FA
from ...analysis import factor_compare as FC
from ...analysis.framework import AnalysisInputError, run_analysis, validate
from ...core import numfmt
from ...core.refusals import Refused
from ..isolation import STALE_NOTE, bound, capture, live
from ..result_view import render
from ..state import AppState
from ..widgets.layout import section_scroll
from ..widgets.refusal_note import RefusalNote
from ..widgets.variable_selector import VariableSelector

INTRO = ("Principal components summarise TOTAL variance; common factors model SHARED variance (R = Lambda Phi Lambda' + "
         "Psi). Retention criteria are descriptive and can disagree: you choose the number of factors, the extraction, "
         "the rotation and the items. Rotated solutions are not unique and factor signs / order are arbitrary. No "
         "universal cutoffs; items are never deleted automatically.")
SETTINGS_KEY = "sx_factor_selection"
COMMON_KEYS = ("input", "matrix", "matrix_type", "n_obs", "ordinal_as_interval", "smooth", "smooth_consent")
TABS = (("fa_matrix", "1 Matrix & suitability"), ("fa_retention", "2 Number of factors"), ("fa_pca", "3 PCA"),
        ("fa_efa", "4 EFA"))


def option_widget(o) -> QWidget:
    if o.kind == "choice":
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
        w.setRange(int(o.min if o.min is not None else -10**6), int(min(o.max if o.max is not None else 2**31 - 1,
                                                                         2**31 - 1)))
        w.setValue(int(o.default))
    else:
        w = QDoubleSpinBox()
        w.setDecimals(o.decimals)
        w.setRange(o.min if o.min is not None else -1e9, o.max if o.max is not None else 1e9)
        w.setSingleStep(0.01)
        w.setValue(float(o.default))
    w.setAccessibleName(o.label)
    return w


def widget_value(w: QWidget) -> Any:
    if isinstance(w, QComboBox):
        return w.currentData()
    if isinstance(w, QCheckBox):
        return w.isChecked()
    if isinstance(w, QLineEdit):
        return w.text()
    return w.value()


def refusal_html(rec: dict[str, Any]) -> str:
    return (f"<h3>Refused [{html.escape(rec['id'])}]</h3><p>{html.escape(rec['reason'])}"
            + (f" <i>{html.escape(rec['detail'])}</i>" if rec.get("detail") else "")
            + f"</p><p><b>Supported alternative:</b> {html.escape(rec['alternative'])}</p><p>Nothing was computed.</p>")


def heat_color(v: float) -> QColor:
    """Diverging blue-white-red shade for a loading in [-1, 1] (display only)."""
    x = max(-1.0, min(1.0, float(v)))
    if x >= 0:
        return QColor(255, int(255 - 120 * x), int(255 - 130 * x))
    return QColor(int(255 + 130 * x), int(255 + 100 * x), 255)


class FactorPage(QWidget):
    def __init__(self, state: AppState):
        super().__init__()
        self.state = state
        self.current = None
        self._ctx = None
        self.common_widgets: dict[str, QWidget] = {}
        self.route_widgets: dict[str, dict[str, QWidget]] = {}
        self.run_buttons: dict[str, QPushButton] = {}
        self.selection: FC.FactorSelection | None = None
        specs = {s.key: s for s in FA.specs()}
        left = QWidget()
        ll = QVBoxLayout(left)
        ibox = QGroupBox("Items (or the columns of a correlation matrix)")
        self.items = VariableSelector(max_height=220, orderable=True)
        QVBoxLayout(ibox).addWidget(self.items)
        ll.addWidget(ibox)
        cbox = QGroupBox("Data and matrix (shared by every step)")
        cf = QFormLayout(cbox)
        for o in specs["fa_matrix"].options:
            w = option_widget(o)
            self.common_widgets[o.key] = w
            cf.addRow(o.label, w)
        ll.addWidget(cbox)
        self.cluster = QComboBox()
        self.cluster.setAccessibleName("Cluster variable (bootstrap)")
        self.tabs = QTabWidget()
        for key, title in TABS:
            tab = QWidget()
            tl = QVBoxLayout(tab)
            form = QFormLayout()
            self.route_widgets[key] = {}
            for o in specs[key].options:
                if o.key in COMMON_KEYS:
                    continue
                w = option_widget(o)
                self.route_widgets[key][o.key] = w
                form.addRow(o.label, w)
            if key == "fa_efa":
                form.addRow("Cluster (optional, bootstrap)", self.cluster)
            tl.addLayout(form)
            if key == "fa_efa":     # v1.6.0 D01 x F08: stored scores -> derived variables (lineage, confirmation)
                self.save_scores = QPushButton("Save factor scores as variables…")
                self.save_scores.setToolTip("Adds one derived variable per factor, bound to this stored solution "
                                            "(frozen weights and training means / SDs); you confirm each one.")
                self.save_scores.setEnabled(False)
                self.save_scores.clicked.connect(self._save_scores)
            btn = QPushButton({"fa_matrix": "Compute matrix, KMO, Bartlett", "fa_retention": "Show retention evidence",
                               "fa_pca": "Run PCA", "fa_efa": "Run EFA"}[key])
            btn.clicked.connect(lambda _=False, k=key: self._run(k))
            self.run_buttons[key] = btn
            tl.addWidget(btn)
            if key == "fa_efa":
                tl.addWidget(self.save_scores)
                # v1.7.0 (integ, tracker A01): explicit EFA -> CFA copy into the CFA / SEM workspace
                self.cfa_copy = QPushButton("Copy to CFA / SEM…")
                self.cfa_copy.setToolTip("Build a confirmatory model from this EFA: you assign (or exclude) every item "
                                         "explicitly; the suggestion is only shown. A new model version opens in the "
                                         "CFA / SEM workspace (not fitted).")
                self.cfa_copy.setEnabled(False)
                self.cfa_copy.clicked.connect(self._copy_to_cfa)
                tl.addWidget(self.cfa_copy)
            tl.addStretch()
            self.tabs.addTab(tab, title)
        self.tabs.addTab(self._compare_tab(), "5 Compare & select")
        ll.addWidget(self.tabs)
        self.note = RefusalNote("Run")
        ll.addWidget(self.note)
        ll.addStretch()
        # right: result + heat map
        right = QWidget()
        rl = QVBoxLayout(right)
        hm_row = QHBoxLayout()
        hm_row.addWidget(QLabel("Loading heat map:"))
        self.heat_kind = QComboBox()
        self.heat_kind.setAccessibleName("Heat map coefficients")
        self.heat_kind.addItem("Pattern coefficients", "pattern")
        self.heat_kind.addItem("Structure coefficients (P Phi)", "structure")
        self.heat_kind.currentIndexChanged.connect(self._show_heat)
        hm_row.addWidget(self.heat_kind)
        hm_row.addStretch()
        rl.addLayout(hm_row)
        self.heat = QTableWidget()
        self.heat.setAccessibleName("Loading heat map")
        self.heat.setMaximumHeight(260)
        rl.addWidget(self.heat)
        self.heat_label = QLabel("")
        self.heat_label.setWordWrap(True)
        rl.addWidget(self.heat_label)
        self.output = QTextBrowser()
        rl.addWidget(self.output, 1)
        split = QSplitter()
        split.addWidget(section_scroll(left, 470))
        split.addWidget(right)
        split.setSizes([480, 900])
        lay = QVBoxLayout(self)
        t = QLabel("Factor Analysis")
        t.setObjectName("pageTitle")
        lay.addWidget(t)
        intro = QLabel(INTRO)
        intro.setWordWrap(True)
        lay.addWidget(intro)
        lay.addWidget(split, 1)
        state.project_changed.connect(self._reload)
        state.project_changed.connect(self._clear)
        state.metadata_changed.connect(self._reload)
        state.result_added.connect(lambda _r: self._refresh_results())
        state.busy_changed.connect(lambda b: [btn.setEnabled(not b) for btn in self.run_buttons.values()])
        self._reload()

    # ---- compare & select tab --------------------------------------------------------------------------------------
    def _compare_tab(self) -> QWidget:
        tab = QWidget()
        tl = QVBoxLayout(tab)
        tl.addWidget(QLabel("Stored PCA / EFA results of this project (immutable; tick two or more):"))
        self.result_list = QListWidget()
        self.result_list.setAccessibleName("Stored factor solutions")
        self.result_list.setMaximumHeight(140)
        tl.addWidget(self.result_list)
        f = QFormLayout()
        self.reference = QComboBox()
        self.reference.setAccessibleName("Reference solution")
        f.addRow("Reference", self.reference)
        self.salient = QDoubleSpinBox()
        self.salient.setRange(0.01, 0.99)
        self.salient.setValue(0.30)
        self.salient.setAccessibleName("Descriptive salience threshold")
        f.addRow("Salient |loading| (descriptive)", self.salient)
        self.low_h2 = QDoubleSpinBox()
        self.low_h2.setRange(0.0, 0.99)
        self.low_h2.setValue(0.20)
        self.low_h2.setAccessibleName("Descriptive low-communality threshold")
        f.addRow("Low communality (descriptive)", self.low_h2)
        self.diag_basis = QComboBox()
        self.diag_basis.addItem("Pattern", "pattern")
        self.diag_basis.addItem("Structure", "structure")
        f.addRow("Diagnostics on", self.diag_basis)
        tl.addLayout(f)
        self.compare_btn = QPushButton("Compare side by side")
        self.compare_btn.clicked.connect(self._compare)
        tl.addWidget(self.compare_btn)
        sbox = QGroupBox("Your selection (explicit; recorded with your reason)")
        sl = QVBoxLayout(sbox)
        self.sel_items = QListWidget()
        self.sel_items.setAccessibleName("Items to retain")
        self.sel_items.setMaximumHeight(140)
        sl.addWidget(self.sel_items)
        self.sel_reason = QLineEdit()
        self.sel_reason.setPlaceholderText("Reason for this selection (required)")
        self.sel_reason.setAccessibleName("Selection reason")
        sl.addWidget(self.sel_reason)
        self.sel_confirm = QCheckBox("I confirm this factor count, extraction, rotation and item set")
        sl.addWidget(self.sel_confirm)
        row = QHBoxLayout()
        self.select_btn = QPushButton("Record selection (reference solution)")
        self.select_btn.clicked.connect(self._record_selection)
        row.addWidget(self.select_btn)
        self.auto_btn = QPushButton("Delete weak items automatically")
        self.auto_btn.setEnabled(False)
        row.addWidget(self.auto_btn)
        sl.addLayout(row)
        self.auto_note = RefusalNote("Automatic deletion")
        sl.addWidget(self.auto_note)
        from ...core.refusals import lookup

        d = lookup("f09.auto_delete")
        self.auto_note.refuse(d.rid, d.reason, self.auto_btn, key="auto")
        tl.addWidget(sbox)
        self.pub_btn = QPushButton("Publication table (reference solution)")
        self.pub_btn.clicked.connect(self._publication)
        tl.addWidget(self.pub_btn)
        return tab

    # ---- state ---------------------------------------------------------------------------------------------------
    def _clear(self) -> None:
        self.current, self._ctx = None, None
        self.output.clear()
        self.heat.clear()
        self.heat.setRowCount(0)
        self.heat.setColumnCount(0)
        self.heat_label.setText("")
        self.note.reset()
        self.selection = None
        if hasattr(self, "cfa_copy"):
            self.cfa_copy.setEnabled(False)

    def _reload(self) -> None:
        ds = self.state.dataset
        names = list(ds.variables) if ds is not None else []
        self.items.set_variables(ds, names)
        keep = self.cluster.currentData()
        self.cluster.clear()
        self.cluster.addItem("(none)", None)
        for n in names:
            self.cluster.addItem(ds.var(n).display_name, n)
        self.cluster.setCurrentIndex(max(0, self.cluster.findData(keep)))
        self._refresh_results()
        proj = self.state.project
        sel = (proj.settings.get(SETTINGS_KEY) if proj is not None else None)
        self.selection = None
        if sel:
            try:
                self.selection = FC.FactorSelection.from_dict(sel)
            except FC.CompareError as e:
                self.output.setHtml(f"<p>{html.escape(str(e))}</p>")

    def _factor_results(self) -> list:
        proj = self.state.project
        if proj is None:
            return []
        return [r for r in proj.results if r.kind in ("fa_efa", "fa_pca") and r.status.value in ("ok", "warning")
                and ((r.values.get("supplement") or {}).get("factor"))]

    def _refresh_results(self) -> None:
        checked = {self.result_list.item(i).data(Qt.UserRole) for i in range(self.result_list.count())
                   if self.result_list.item(i).checkState() == Qt.Checked}
        self.result_list.clear()
        self.reference.clear()
        for r in self._factor_results():
            try:
                lab = FC.solution(r).label
            except (FC.CompareError, KeyError, TypeError, ValueError):
                continue
            it = QListWidgetItem(f"{lab} (n = {r.n_used})")
            it.setData(Qt.UserRole, r.id)
            it.setFlags(it.flags() | Qt.ItemIsUserCheckable)
            it.setCheckState(Qt.Checked if r.id in checked else Qt.Unchecked)
            self.result_list.addItem(it)
            self.reference.addItem(lab, r.id)

    def request(self, key: str) -> tuple[dict[str, list[str]], dict[str, Any]]:
        vars_ = {"items": self.items.selected()}
        if key == "fa_efa" and self.cluster.currentData():
            vars_["cluster"] = [self.cluster.currentData()]
        opts = {k: widget_value(w) for k, w in self.common_widgets.items()}
        opts.update({k: widget_value(w) for k, w in self.route_widgets[key].items()})
        return vars_, opts

    def _show_refusal(self, rec: dict[str, Any], key: str) -> None:
        self.output.setHtml(refusal_html(rec))
        self.note.refuse(rec["id"], rec["reason"] + (f" {rec['detail']}" if rec.get("detail") else ""),
                         self.run_buttons[key], key=key)

    # ---- run -----------------------------------------------------------------------------------------------------
    def _run(self, key: str) -> None:
        from ...analysis.builders import BY_KEY

        ds = self.state.dataset
        if ds is None:
            return
        spec = BY_KEY[key]
        vars_, opts = self.request(key)
        self.note.reset()
        try:
            validate(spec, ds, vars_, opts)
        except Refused as e:
            self._show_refusal(e.as_dict(), key)
            return
        except AnalysisInputError as e:
            self.output.setHtml(f"<p>{html.escape(str(e))}</p>")
            return
        self.output.setHtml("<p>Running in R…</p>")
        ctx = capture(self.state)
        stale = lambda: self.output.setHtml(f"<p>{STALE_NOTE}</p>")  # noqa: E731
        self.state.run_r(lambda s: run_analysis(s, ds, spec, vars_, opts),
                         bound(self.state, ctx, lambda o: self._done(o, key, ctx), stale),
                         bound(self.state, ctx, lambda m: self.output.setHtml(
                             f"<p style='color:#c62828'>{html.escape(m)}</p>"), stale))

    def _done(self, out, key: str, ctx=None) -> None:
        result, artifacts = out
        self.state.add_result(result, artifacts)
        self.current, self._ctx = result, ctx if ctx is not None else capture(self.state)
        rec = result.values.get("refusal")
        if rec:
            self._show_refusal(rec, key)
            return
        render(self.output, result, artifacts)
        self._show_heat()
        from ...core.factor_scores import scores_block
        self.save_scores.setEnabled(result.kind == "fa_efa" and isinstance(scores_block(result), dict))
        self.cfa_copy.setEnabled(result.kind == "fa_efa")

    def _copy_to_cfa(self) -> bool:
        """v1.7.0 A01: the assignment dialog, then the copy (analysis.sem.cfa_copy) is handed to the CFA / SEM page
        (open_preconfigured), which adds it through SemController as a new model version."""
        from ..sem.efa_copy import EfaCopyDialog

        r, ctx = self.current, self._ctx
        if r is None or r.kind != "fa_efa" or not live(self.state, ctx):
            return False
        dlg = EfaCopyDialog(r, self.state.dataset, self)
        if dlg.exec() != EfaCopyDialog.Accepted or dlg.model is None or not live(self.state, ctx):
            return False
        self.state.open_preconfigured.emit("CFA / SEM", {"page": "CFA / SEM", "key": "", "sem_model": dlg.model,
                                                         "name": "CFA from EFA"})
        return True

    def _save_scores(self) -> None:
        """One confirmed derived variable per factor (core.factor_scores; op factor_score, D01 lineage)."""
        from PySide6.QtWidgets import QDialog, QInputDialog

        from ...core import factor_scores as FS
        from ...core.dataset import DatasetError
        from ..derive_dialogs import ConfirmDeriveDialog
        from ..isolation import confirm_still

        r, ctx = self.current, self._ctx
        ds = self.state.dataset
        if r is None or ds is None or not live(self.state, ctx):
            return
        try:
            sol = FS.solution_from_result(r)
        except Refused as e:
            self._show_refusal(e.as_dict(), "fa_efa")
            return
        for f in sol["factors"]:
            name, ok = QInputDialog.getText(self, "Save factor score", f"Name of the new variable for {f}:",
                                            text=f"{f}_{sol['method']}_score")
            if not ok or not confirm_still(self, "Save factor score", self.state, ctx, ds):
                return
            try:
                spec = FS.factor_score_spec(r, f, name.strip())
                values, _sample, flags = ds.preview_derived(spec)
                FS.verify_against_result(ds, spec, r)
            except (Refused, DatasetError) as e:
                if isinstance(e, Refused):
                    self._show_refusal(e.as_dict(), "fa_efa")
                else:
                    self.output.setHtml(f"<p>{html.escape(str(e))}</p>")
                return
            if ConfirmDeriveDialog(ds, spec, values, flags, self).exec() != QDialog.Accepted:
                continue
            if not confirm_still(self, "Save factor score", self.state, ctx, ds):
                return
            try:
                FS.add_factor_score(ds, r, f, name.strip(), confirmed=True)
            except (Refused, DatasetError) as e:
                self.output.setHtml(f"<p>{html.escape(str(e))}</p>")
                return
        self.state.notify_metadata_changed()

    # ---- heat map --------------------------------------------------------------------------------------------------
    def heat_cells(self) -> tuple[list[str], list[str], list[list[float]], str]:
        """(items, factor names, values, label) of the shown heat map, from the stored result values only."""
        r = self.current
        if r is None or r.kind not in ("fa_efa", "fa_pca"):
            return [], [], [], ""
        sol = FC.solution(r)
        kind = self.heat_kind.currentData()
        if kind == "structure" and sol.oblique:
            M, label = sol.structure, "STRUCTURE coefficients (P Phi): correlations of items with factors"
        elif kind == "structure":
            M, label = sol.pattern, "Orthogonal solution: structure = pattern (identical)"
        else:
            M, label = sol.pattern, ("PATTERN coefficients (oblique: regression weights, factors correlated)"
                                     if sol.oblique else "Loadings (orthogonal: pattern = structure)")
        if sol.kind == "fa_pca":
            label = "Component loadings (variable-component correlations) - components, not factors"
        pre = "PC" if sol.kind == "fa_pca" else "F"
        return list(sol.items), [f"{pre}{j + 1}" for j in range(sol.m)], M.tolist(), label

    def _show_heat(self) -> None:
        items, facs, vals, label = self.heat_cells()
        self.heat.clear()
        self.heat.setRowCount(len(items))
        self.heat.setColumnCount(len(facs))
        self.heat.setHorizontalHeaderLabels(facs)
        self.heat.setVerticalHeaderLabels(items)
        for i, row in enumerate(vals):
            for j, v in enumerate(row):
                cell = QTableWidgetItem(numfmt.fmt_num(v))
                cell.setBackground(heat_color(v))
                cell.setToolTip(f"{items[i]}, {facs[j]}: {v!r}")
                self.heat.setItem(i, j, cell)
        self.heat_label.setText(label + (". Signs and order of factors are arbitrary." if label else ""))

    # ---- F09 -------------------------------------------------------------------------------------------------------
    def _checked_results(self) -> list:
        ids = [self.result_list.item(i).data(Qt.UserRole) for i in range(self.result_list.count())
               if self.result_list.item(i).checkState() == Qt.Checked]
        by_id = {r.id: r for r in self._factor_results()}
        return [by_id[i] for i in ids if i in by_id]

    def _thresholds(self) -> FC.Thresholds:
        return FC.Thresholds(self.salient.value(), self.low_h2.value(), self.diag_basis.currentData())

    def _compare(self) -> None:
        res = self._checked_results()
        if len(res) < 2:
            self.output.setHtml("<p>Tick at least two stored solutions.</p>")
            return
        sols = [FC.solution(r) for r in res]
        ref_id = self.reference.currentData()
        ref = next((i for i, r in enumerate(res) if r.id == ref_id), 0)
        try:
            cmp = FC.compare(sols, ref, self._thresholds())
        except FC.CompareError as e:
            self.output.setHtml(f"<p>{html.escape(str(e))}</p>")
            return
        self.output.setHtml(compare_html(cmp))
        self._fill_selection_items(sols[ref])

    def _fill_selection_items(self, sol: FC.Solution) -> None:
        cur = set(self.selection.current["items"]) if self.selection and self.selection.current else set(sol.items)
        self.sel_items.clear()
        for name in sol.items:
            it = QListWidgetItem(name)
            it.setFlags(it.flags() | Qt.ItemIsUserCheckable)
            it.setCheckState(Qt.Checked if name in cur else Qt.Unchecked)
            self.sel_items.addItem(it)

    def _record_selection(self) -> None:
        res = {r.id: r for r in self._factor_results()}
        r = res.get(self.reference.currentData())
        if r is None:
            self.output.setHtml("<p>Choose the reference solution you select.</p>")
            return
        sol = FC.solution(r)
        if self.sel_items.count() == 0:
            self._fill_selection_items(sol)
        items = [self.sel_items.item(i).text() for i in range(self.sel_items.count())
                 if self.sel_items.item(i).checkState() == Qt.Checked]
        if self.selection is None or set(self.selection.items_pool) != set(sol.items) and not self.selection.entries:
            self.selection = FC.FactorSelection(tuple(sol.items))
        try:
            entry = self.selection.select(sol, items=items, reason=self.sel_reason.text(),
                                          confirmed=self.sel_confirm.isChecked(),
                                          evidence={"diagnostics": FC.diagnostics(sol, self._thresholds())})
        except (FC.CompareError, Refused) as e:
            self.output.setHtml(f"<p>{html.escape(str(e))}</p>")
            return
        proj = self.state.project
        if proj is not None:
            proj.settings[SETTINGS_KEY] = self.selection.to_dict()
            self.state.dirty = True
        self.sel_confirm.setChecked(False)
        self.output.setHtml(f"<h3>Selection {entry['number']} recorded</h3><p>{html.escape(entry['label'])}; "
                            f"{len(entry['items'])} items; removed by you: "
                            f"{html.escape(', '.join(entry['removed']) or 'none')}. Reason: "
                            f"{html.escape(entry['reason'])}</p><p>Use it in the Scale Development assistant's "
                            "factor-analysis step (the assistant still asks you to confirm any new scale version).</p>")

    def _publication(self) -> None:
        res = {r.id: r for r in self._factor_results()}
        r = res.get(self.reference.currentData())
        if r is None:
            self.output.setHtml("<p>No stored solution.</p>")
            return
        self.output.setHtml(publication_html(FC.publication_table(FC.solution(r))))

    def shown(self) -> bool:
        return self.current is not None and live(self.state, self._ctx)


def _f(v: Any) -> str:
    if v is None or v != v:
        return "-"
    return numfmt.fmt_num(v)


def compare_html(cmp: dict[str, Any]) -> str:
    out = [f"<h3>Side-by-side comparison</h3><p>{html.escape(cmp['note'])}</p>"]
    th = cmp["thresholds"]
    out.append(f"<p>Descriptive thresholds (your settings, not universal cutoffs): salient |loading| >= "
               f"{_f(th['salient'])}, low communality < {_f(th['low_communality'])}, on {th['use']}.</p>")
    for s in cmp["solutions"]:
        head = html.escape(s["label"]) + (" (reference)" if s["reference"] else "")
        out.append(f"<h4>{head}</h4><p>n = {s['spec']['n']}; matrix: {html.escape(str(s['spec']['matrix']))}; "
                   f"{'same sample as the reference' if s['same_sample'] else '<b>DIFFERENT SAMPLE</b>'}"
                   + (f" (n difference {s['n_difference']:+d})" if s.get("n_difference") else "") + "</p>")
        if s.get("refusal"):
            r = s["refusal"]
            out.append(f"<p>[{html.escape(r['id'])}] {html.escape(r['reason'])} {html.escape(r['detail'])}</p>")
        al = s["alignment"]
        cong = ", ".join(f"F{i + 1}: {'unmatched' if c is None or (al['order'][i] is None) or al['signs'][i] != al['signs'][i] else _f(c)}"
                         for i, c in enumerate(al["congruence"]))
        out.append(f"<p>Tucker congruence with the reference after alignment: {cong}. {html.escape(al['note'])}</p>")
        flagged = [d for d in s["diagnostics"] if d["cross_loading"] or d["no_salient"] or d["low_communality"]]
        if flagged:
            out.append("<ul>" + "".join(
                f"<li>{html.escape(d['item'])}: " + ", ".join(
                    x for x, on in (("cross-loading", d["cross_loading"]), ("no salient loading", d["no_salient"]),
                                    (f"low communality ({_f(d['communality'])})", d["low_communality"])) if on)
                + "</li>" for d in flagged) + "</ul><p>Flags describe what to inspect; nothing is removed.</p>")
    return "".join(out)


def publication_html(tab: dict[str, Any]) -> str:
    cols = tab["columns"]
    rows = "".join("<tr>" + "".join(f"<td>{html.escape(str(r[c])) if c == 'item' else _f(r[c])}</td>" for c in cols)
                   + "</tr>" for r in tab["rows"])
    meta = tab["meta"]
    out = (f"<h3>Publication table ({html.escape(meta['kind'])})</h3><p>{html.escape(meta['method'])}, rotation "
           f"{html.escape(meta['rotation'])}; {html.escape(meta['matrix'])}; N = {meta['n']}.</p>"
           f"<table border='1' cellspacing='0' cellpadding='3'><tr>"
           + "".join(f"<th>{html.escape(c)}</th>" for c in cols) + f"</tr>{rows}</table>")
    if tab.get("phi"):
        out += ("<p>Factor correlations (Phi):</p><table border='1' cellspacing='0' cellpadding='3'>"
                + "".join("<tr>" + "".join(f"<td>{_f(v)}</td>" for v in row) + "</tr>" for row in tab["phi"])
                + "</table>")
    return out + f"<p>{html.escape(tab['notes'])}</p>"
