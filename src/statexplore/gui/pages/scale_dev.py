"""v1.6.0 Scale Development workspace (workstream B, R09 / R10): a user-confirmed, versioned workflow
item screening -> factor analysis -> reliability -> score definition. Diagnostics only: no item is ever removed,
reversed or recoded automatically (r10.auto_removal); each step advances only after explicit confirmation
(r10.unconfirmed_step); every retention change is a new scale version (history kept; cancel discards only the draft).

Adapter notes: the factor-analysis step links to the PCA/EFA workspace (workstream D) by recording the result the user
reviewed; the score-definition step hands the confirmed version (items + DECLARED reverse items) to the questionnaire
scoring of workstream A (core.scoring) when that is merged -- until then it records the definition only.
"""
from __future__ import annotations

import html

from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QGroupBox, QHBoxLayout, QLabel, QLineEdit, QListWidget, QPushButton, QSplitter,
    QTextBrowser, QVBoxLayout, QWidget,
)

from ...analysis import scale_assistant as SA
from ...analysis.framework import run_analysis
from ...core.refusals import Refused
from ..isolation import STALE_NOTE, bound, capture
from ..result_view import render
from ..state import AppState
from ..widgets.layout import section_scroll
from ..widgets.refusal_note import RefusalNote
from ..widgets.variable_selector import VariableSelector
from .reliability import refusal_html


class ScaleDevelopmentPage(QWidget):
    def __init__(self, state: AppState):
        super().__init__()
        self.state = state
        self.assistant: SA.ScaleAssistant | None = None
        left = QWidget()
        ll = QVBoxLayout(left)
        sbox = QGroupBox("1. Item pool and declared reverse items")
        sl = QVBoxLayout(sbox)
        self.name = QLineEdit("Scale")
        self.name.setAccessibleName("Scale name")
        sl.addWidget(self.name)
        self.pool = VariableSelector(max_height=180, orderable=True)
        sl.addWidget(QLabel("Items:"))
        sl.addWidget(self.pool)
        self.reverse = VariableSelector(max_height=120)
        self.reverse.setAccessibleName("Declared reverse items")
        sl.addWidget(QLabel("Reverse-worded items (declared; never inferred):"))
        sl.addWidget(self.reverse)
        self.start_btn = QPushButton("Start scale development")
        self.start_btn.clicked.connect(self._start)
        sl.addWidget(self.start_btn)
        ll.addWidget(sbox)
        wbox = QGroupBox("2. Workflow (each step needs your confirmation)")
        wl = QVBoxLayout(wbox)
        self.steps = QListWidget()
        self.steps.setAccessibleName("Workflow steps")
        wl.addWidget(self.steps)
        row = QHBoxLayout()
        self.diag_btn = QPushButton("Run step diagnostics")
        self.diag_btn.clicked.connect(self._diagnostics)
        self.confirm_chk = QCheckBox("I reviewed this step")
        self.confirm_btn = QPushButton("Confirm step")
        self.confirm_btn.clicked.connect(self._confirm_step)
        self.next_btn = QPushButton("Next step")
        self.next_btn.clicked.connect(self._next)
        for w in (self.diag_btn, self.confirm_chk, self.confirm_btn, self.next_btn):
            row.addWidget(w)
        wl.addLayout(row)
        self.factor_ref = QLineEdit()
        self.factor_ref.setPlaceholderText("PCA/EFA result reviewed (result id or note)")
        self.factor_ref.setAccessibleName("Factor analysis result reviewed")
        wl.addWidget(self.factor_ref)
        ll.addWidget(wbox)
        vbox = QGroupBox("3. Scale versions (a change of items is a new version, only after confirmation)")
        vl = QVBoxLayout(vbox)
        self.versions = QListWidget()
        self.versions.setAccessibleName("Scale versions")
        vl.addWidget(self.versions)
        self.keep = VariableSelector(max_height=160)
        vl.addWidget(QLabel("Items of the proposed version (choose yourself):"))
        vl.addWidget(self.keep)
        self.reason = QLineEdit()
        self.reason.setPlaceholderText("Reason for the new version (kept in the history)")
        self.reason.setAccessibleName("Reason for the new version")
        vl.addWidget(self.reason)
        vr = QHBoxLayout()
        self.propose_btn = QPushButton("Propose version")
        self.propose_btn.clicked.connect(self._propose)
        self.version_chk = QCheckBox("I confirm this new scale version")
        self.version_btn = QPushButton("Create version")
        self.version_btn.clicked.connect(self._confirm_version)
        self.cancel_btn = QPushButton("Cancel draft")
        self.cancel_btn.clicked.connect(self._cancel)
        for w in (self.propose_btn, self.version_chk, self.version_btn, self.cancel_btn):
            vr.addWidget(w)
        vl.addLayout(vr)
        cr = QHBoxLayout()
        self.va, self.vb = QComboBox(), QComboBox()
        self.va.setAccessibleName("Version A")
        self.vb.setAccessibleName("Version B")
        self.compare_btn = QPushButton("Compare versions (same respondents)")
        self.compare_btn.clicked.connect(self._compare)
        for w in (self.va, self.vb, self.compare_btn):
            cr.addWidget(w)
        vl.addLayout(cr)
        ll.addWidget(vbox)
        self.note = RefusalNote("Scale development")
        ll.addWidget(self.note)
        ll.addStretch()
        self.output = QTextBrowser()
        split = QSplitter()
        split.addWidget(section_scroll(left, 480))
        split.addWidget(self.output)
        split.setSizes([500, 860])
        lay = QVBoxLayout(self)
        t = QLabel("Scale Development")
        t.setObjectName("pageTitle")
        lay.addWidget(t)
        intro = QLabel("Diagnostics only. StatExplore never removes, reverses or recodes items for you; thresholds are "
                       "descriptive and configurable, and high reliability is not evidence of validity or of a single "
                       "dimension.")
        intro.setWordWrap(True)
        lay.addWidget(intro)
        lay.addWidget(split, 1)
        state.project_changed.connect(self._reset)
        state.metadata_changed.connect(self._reload)
        self._reset()

    # ---- state ---------------------------------------------------------------------------------------------------
    def _reset(self) -> None:
        self.assistant = None
        self.output.clear()
        self.note.reset()
        self._reload()
        self._refresh()

    def _reload(self) -> None:
        ds = self.state.dataset
        names = list(ds.variables) if ds is not None else []
        self.pool.set_variables(ds, names)
        self.reverse.set_variables(ds, names)

    def _refresh(self) -> None:
        a = self.assistant
        self.steps.clear()
        self.versions.clear()
        self.va.clear()
        self.vb.clear()
        on = a is not None
        for w in (self.diag_btn, self.confirm_btn, self.next_btn, self.propose_btn, self.version_btn, self.cancel_btn,
                  self.compare_btn):
            w.setEnabled(on)
        if not on:
            self.keep.set_variables(self.state.dataset, [])
            return
        for s in SA.STEPS:
            st = a.steps[s]
            mark = "→ " if s == a.current else "   "
            self.steps.addItem(f"{mark}{SA.STEP_LABELS[s]}: " + ("confirmed" if st.confirmed else "not confirmed"))
        for v in a.versions:
            label = f"v{v.number}: {len(v.items)} items" + (f" (from v{v.parent}: {v.reason})" if v.parent else "")
            self.versions.addItem(label)
            self.va.addItem(f"v{v.number}", v.number)
            self.vb.addItem(f"v{v.number}", v.number)
        self.vb.setCurrentIndex(self.vb.count() - 1)
        self.keep.set_variables(self.state.dataset, list(a.versions[0].items), keep=True)

    def _refuse(self, e: Refused) -> None:
        self.output.setHtml(refusal_html(e.as_dict()))
        self.note.refuse(e.rid, e.reason + (f" {e.detail}" if e.detail else ""), key="step")

    # ---- actions -------------------------------------------------------------------------------------------------
    def _start(self) -> None:
        try:
            self.assistant = SA.ScaleAssistant(self.name.text().strip() or "Scale", self.pool.selected(),
                                               self.reverse.selected())
        except Refused as e:
            self._refuse(e)
            return
        except ValueError as e:
            self.output.setHtml(f"<p>{html.escape(str(e))}</p>")
            return
        self.note.reset()
        self._refresh()
        self.keep.set_selected(list(self.assistant.active.items))

    def _diagnostics(self) -> None:
        a, ds = self.assistant, self.state.dataset
        if a is None or ds is None:
            return
        items = list(a.active.items)
        if a.current == "screening":
            from ...analysis.item_screening import screen

            res = screen(ds, items, reverse_items=a.active.reverse_items)
            self.state.add_result(res, {})
            a.attach("screening", result_id=res.id)
            render(self.output, res, {})
        elif a.current == "factor":
            a.attach("factor", reviewed=self.factor_ref.text().strip())
            self.output.setHtml("<p>Examine the dimensionality of these items in the PCA / EFA workspace (parallel "
                                "analysis, loadings), then record the result you reviewed above and confirm. Nothing "
                                "is decided automatically.</p>")
        elif a.current == "reliability":
            self._run_spec("rel_omega" if len(items) >= 3 else "rel_alpha", {"items": items},
                           {"ci": "bca"}, lambda r: a.attach("reliability", result_id=r.id))
        else:
            a.attach("score_definition", items=items, reverse_items=list(a.active.reverse_items))
            self.output.setHtml("<p>Score definition of scale version " + str(a.active.number) + ": "
                                + html.escape(", ".join(ds.var(i).display_name for i in items))
                                + ". Reverse-worded (declared): "
                                + html.escape(", ".join(a.active.reverse_items) or "none")
                                + ". Define the score (sum / mean, minimum answered) in the Score definition tool; "
                                  "confirm here to record the version used.</p>")
        self._refresh()

    def _run_spec(self, key, vars_, opts, after) -> None:
        from ...analysis.builders import BY_KEY

        ds = self.state.dataset
        ctx = capture(self.state)
        stale = lambda: self.output.setHtml(f"<p>{STALE_NOTE}</p>")  # noqa: E731

        def done(out):
            res, art = out
            self.state.add_result(res, art)
            after(res)
            if res.values.get("refusal"):
                self.output.setHtml(refusal_html(res.values["refusal"]))
            else:
                render(self.output, res, art)
            self._refresh()
        try:
            self.state.run_r(lambda s: run_analysis(s, ds, BY_KEY[key], vars_, opts), bound(self.state, ctx, done, stale),
                             bound(self.state, ctx, lambda m: self.output.setHtml(f"<p>{html.escape(m)}</p>"), stale))
        except Refused as e:
            self._refuse(e)

    def _confirm_step(self) -> None:
        a = self.assistant
        if a is None:
            return
        try:
            a.confirm_step(a.current, confirmed=self.confirm_chk.isChecked())
        except Refused as e:
            self._refuse(e)
            return
        self.confirm_chk.setChecked(False)
        self.note.reset()
        self._refresh()

    def _next(self) -> None:
        a = self.assistant
        if a is None:
            return
        try:
            a.advance()
        except Refused as e:
            self._refuse(e)
            return
        self.note.reset()
        self._refresh()

    def _propose(self) -> None:
        a = self.assistant
        if a is None:
            return
        try:
            d = a.propose(self.keep.selected(), self.reason.text())
        except Refused as e:
            self._refuse(e)
            return
        except ValueError as e:
            self.output.setHtml(f"<p>{html.escape(str(e))}</p>")
            return
        self.output.setHtml("<p>Draft (not yet a version): removed " + html.escape(", ".join(d["removed"]) or "none")
                            + "; added " + html.escape(", ".join(d["added"]) or "none") + ". Tick the confirmation "
                            "and press Create version, or Cancel draft.</p>")

    def _confirm_version(self) -> None:
        a = self.assistant
        if a is None:
            return
        try:
            v = a.confirm_version(confirmed=self.version_chk.isChecked())
        except Refused as e:
            self._refuse(e)
            return
        except ValueError as e:
            self.output.setHtml(f"<p>{html.escape(str(e))}</p>")
            return
        self.version_chk.setChecked(False)
        self.note.reset()
        self.output.setHtml(f"<p>Scale version v{v.number} created (digest {v.digest[:12]}…). Earlier versions and the "
                            "history are kept; reliability and score definition must be confirmed again.</p>")
        self._refresh()

    def _cancel(self) -> None:
        if self.assistant is not None:
            self.assistant.cancel()
            self.output.setHtml("<p>Draft discarded; versions and history are unchanged.</p>")
            self._refresh()

    def _compare(self) -> None:
        a = self.assistant
        if a is None or self.va.currentData() == self.vb.currentData():
            self.output.setHtml("<p>Choose two different versions.</p>")
            return
        req = a.comparison_request(self.va.currentData(), self.vb.currentData())
        self._run_spec(req["key"], req["vars"], req["opts"], lambda r: None)
