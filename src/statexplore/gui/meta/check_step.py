"""Step 3, Check: findings, the choice for each of them with its consequence, and every row with its state and reason."""
from __future__ import annotations

from typing import Any

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import (QButtonGroup, QCheckBox, QHBoxLayout, QLineEdit, QListWidget, QPushButton, QRadioButton, QSplitter,
                               QTableView, QTabWidget, QVBoxLayout, QWidget)

from ...analysis.meta import check as CK
from ...analysis.meta.refusals import MetaRefused, lookup
from ..widgets.layout import FlowLayout, section_scroll
from . import decisions as D
from .controller import names_of
from .parts import Panel, combo, label, say, status_label
from .tables import FindingsModel, PickerView, RowPicker, StudyTable, setup_table
from .wording import ROLE_TEXT, finding

ROW_FILTERS = (("all", "All rows", None), ("included", "Included", (CK.INCLUDED,)), ("held", "Needs a choice", (CK.HELD,)),
               ("out", "Not in the analysis", (CK.EXCLUDED, CK.NO_CONTRIBUTION, CK.HELD)),
               ("excluded", "Left out", (CK.EXCLUDED,)))


class DecisionBox(QWidget):
    """One finding (or rows picked by the person): choices, what they need, the consequence, then the confirmation."""
    go_to = Signal(str)

    def __init__(self, ctl: Any):
        super().__init__()
        self.ctl = ctl
        self.issue: CK.Issue | None = None
        self.ck: CK.Check | None = None
        self.choice: D.Choice | None = None
        lay = QVBoxLayout(self)
        self.head = status_label("Selected finding", "metaHead")
        lay.addWidget(self.head)
        self.advice = label("", "guide")
        lay.addWidget(self.advice)
        self.go = QPushButton("")
        self.go.clicked.connect(self._go)
        lay.addWidget(self.go, 0, Qt.AlignLeft)
        self.radios = QVBoxLayout()
        lay.addLayout(self.radios)
        self.group: QButtonGroup | None = None
        self.option = combo("Meaning")
        self.option.activated.connect(lambda _i: self._later())
        lay.addWidget(self.option)
        krow = QHBoxLayout()
        self.keep_head = label("")
        self.keep = combo("Keep only")
        self.keep.activated.connect(self._keep_only)
        krow.addWidget(self.keep_head)
        krow.addWidget(self.keep, 1)
        lay.addLayout(krow)
        self.picker = RowPicker(self)
        self.picker.picked.connect(self._later)
        self.pick_view = PickerView(self.picker, "Rows to leave out")
        lay.addWidget(self.pick_view)
        self.reason_head = label("")
        lay.addWidget(self.reason_head)
        self.reason = QLineEdit()
        self.reason.textChanged.connect(lambda _t: self._buttons())        # typing never runs the check
        self.reason.returnPressed.connect(self._confirm)
        self.reason_head.setBuddy(self.reason)
        lay.addWidget(self.reason)
        self.post_hoc = QCheckBox("I decided this after seeing results")
        lay.addWidget(self.post_hoc)
        self.effect = status_label("What this choice changes", "consequence")
        lay.addWidget(self.effect)
        self.ok = QPushButton("Confirm this choice")
        self.ok.setObjectName("primary")
        self.ok.clicked.connect(self._confirm)
        lay.addWidget(self.ok, 0, Qt.AlignLeft)
        lay.addStretch()
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.setInterval(120)
        self.timer.timeout.connect(self.preview)
        self.previewed: Any = None               # the proposal whose consequence is shown

    def _go(self) -> None:
        if self.go.property("step"):
            self.go_to.emit(self.go.property("step"))
        else:
            page = self.go.property("page")
            self.ctl.state.open_preconfigured.emit(page, {"page": page, "key": "", "estimator": ""})

    # ---- subject ---------------------------------------------------------------------------------------------------------
    def show(self, issue: CK.Issue | None, ck: CK.Check | None, rows: tuple[int, ...] = ()) -> None:  # noqa: A003
        self.issue, self.ck, self.choice, self.previewed = issue, ck, None, None
        self.timer.stop()
        while self.radios.count():
            w = self.radios.takeAt(0).widget()
            w.hide()
            w.deleteLater()
        self.group = QButtonGroup(self)
        self.reason.clear()
        self.go.setVisible(False)
        if ck is None or (issue is None and not rows):
            say(self.head, "Select a finding to see what you can do." if ck is not None and ck.issues else
                "No findings." if ck is not None else "")
            self.advice.setText("")
            self._parts()
            return
        if issue is None:
            say(self.head, f"{len(rows)} selected {'row' if len(rows) == 1 else 'rows'}")
            self.advice.setText("")
        else:
            d = lookup(issue.rid)
            say(self.head, finding(issue, self.ctl.syn, advice=False))
            self.advice.setText(f"You can: {d.alternative}.")
            step, page = D.GO_TO.get(issue.rid, ""), D.OTHER_PAGE.get(issue.rid, "")
            if step or page:
                self.go.setText(f"Go to {step or page}".replace("&", "&&"))
                self.go.setProperty("step", step)
                self.go.setProperty("page", page)
                self.go.setVisible(True)
        found = D.choices(issue, ck) if issue is None or issue.level == "block" else []
        for c in found:
            b = QRadioButton(c.label)
            b.toggled.connect(lambda on, c=c: self._choose(c) if on else None)
            self.group.addButton(b)
            self.radios.addWidget(b)
        want = set(rows or (issue.rows if issue else ()))
        role = D.VALUE_ROLE.get(issue.rid if issue else "") or ("design" if issue and issue.rid in (
            "meta.dep.design", "meta.dep.cluster", "meta.dep.paired") else "report" if issue and issue.rid == "meta.dep.report"
            else "cohort" if issue and issue.rid == "meta.dep.cohort" else "")
        if issue and issue.rid in ("meta.dep.control", "meta.dep.arm", "meta.dep.same_arm"):
            extra_ids = {r.row: " / ".join(f"{r.ids[a]} ({text})" for a, text in CK.ARM_ROLES.items() if r.ids.get(a))
                         for r in ck.rows}
        else:
            extra_ids = None
        hit = [r for r in ck.rows if r.row in want and r.state != CK.EXCLUDED]
        extra = (ROLE_TEXT[role],) if role else ("Groups",) if extra_ids else ()
        items = [(r.row, [str(r.row), r.label, *([r.ids.get(role, "")] if role else [extra_ids[r.row]] if extra_ids else [])])
                 for r in hit]
        preset = want if issue is None or issue.rid.startswith(("meta.row.", "meta.sparse.")) else ()
        self.picker.set_items(items, ("Leave out", "Row", "Study", *extra), preset)
        self.pick_view.resizeColumnsToContents()
        self.pick_view.setFixedHeight(self.pick_view.horizontalHeader().sizeHint().height() + 24 * max(1, min(len(items), 6)) + 4)
        self.keep.clear()
        if issue and issue.rid in D.VALUE_ROLE:
            values = list(dict.fromkeys(r.ids.get(role, "") for r in hit))
            self.keep.addItem("Choose", None)
            for v in values:
                self.keep.addItem(v or "(empty)", v)
            self.keep_head.setText(f"Keep only this {ROLE_TEXT[role].lower()}")
        self.post_hoc.setChecked(self.ctl.seen_results())
        self._parts()
        if len(found) == 1:
            self.group.buttons()[0].setChecked(True)

    def _choose(self, c: D.Choice) -> None:
        self.choice = c
        self.option.clear()
        if c.options:
            self.option.addItem("Choose the number" if c.id == "decimals" else "Choose the meaning", None)
            for v, t in c.options:
                self.option.addItem(t, v)
        self._parts()
        self._later()

    def _parts(self) -> None:
        c = self.choice
        self.option.setVisible(bool(c and c.options))
        self.pick_view.setVisible(bool(c and c.rows))
        many = bool(c and c.rows and self.keep.count() > 1)
        self.keep.setVisible(many)
        self.keep_head.setVisible(many)
        self.post_hoc.setVisible(bool(c and c.rows))
        self.reason.setVisible(bool(c and c.reason))
        self.reason_head.setVisible(bool(c and c.reason))
        if c and c.reason:
            self.reason_head.setText(c.reason)
            self.reason.setAccessibleName(c.reason)
        self.ok.setVisible(c is not None)
        self.ok.setText(c.confirm if c else "")
        say(self.effect, "")
        self._buttons()

    def _keep_only(self, _i: int) -> None:
        v = self.keep.currentData()
        if v is not None:
            role = D.VALUE_ROLE[self.issue.rid]
            by = {r.row: r.ids.get(role, "") for r in self.ck.rows}
            self.picker.set_on([row for row, _t in self.picker.items if by[row] != v])

    # ---- proposal ----------------------------------------------------------------------------------------------------------
    def _proposal(self, reason: str) -> Any:
        """The changed synthesis, or a text that says what is still missing."""
        c = self.choice
        if c is None:
            return "Choose what to do."
        rows = tuple(sorted(self.picker.on)) if c.rows else ()
        if c.rows and not rows:
            return "Tick the rows to leave out."
        if c.options and not self.option.currentData():
            return "Choose the number of decimals." if c.id == "decimals" else "Choose the meaning."
        try:
            return c.build(self.ctl.syn, rows, reason, self.option.currentData() or "", self.post_hoc.isChecked())
        except MetaRefused as e:
            return f"This choice is not possible: {e.detail or e.reason}."

    def _later(self) -> None:
        self.previewed = None
        self._buttons()
        self.timer.start()

    def preview(self) -> None:
        """Show what would change. Uses a full check of the proposal, once per choice, not per key stroke."""
        self.timer.stop()
        if self.choice is None or self.ck is None:
            return
        p = self._proposal("")
        if isinstance(p, str):
            say(self.effect, p)
        else:
            say(self.effect, "If you confirm this:\n" + "\n".join(D.consequence(self.ctl.dataset, self.ck, p)))
            self.previewed = p
        self._buttons()

    def _ready(self) -> bool:
        return self.previewed is not None and (not self.choice.reason or bool(self.reason.text().strip()))

    def _buttons(self) -> None:
        ready = self.choice is not None and self._ready()
        self.ok.setEnabled(ready)
        why = "" if ready or self.choice is None else (
            "Write the reason first." if self.previewed is not None else "The change must be shown first.")
        self.ok.setAccessibleDescription(why)
        self.ok.setToolTip(why)

    def _confirm(self) -> None:
        if self.choice is not None and self._ready():
            self.ctl.set(self._proposal(self.reason.text().strip()), "decision")


class CheckPanel(Panel):
    go_to = Signal(str)

    def __init__(self, ctl: Any):
        super().__init__(ctl)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        self.summary = status_label("Summary of the check")
        lay.addWidget(self.summary)
        self.split = QSplitter(Qt.Vertical)
        lay.addWidget(self.split, 1)
        top = QSplitter(Qt.Horizontal)
        # ---- findings ----
        self.tabs = QTabWidget()
        fw = QWidget()
        F = QVBoxLayout(fw)
        bar = QHBoxLayout()
        self.kind = combo("Show findings", (("all", "All findings"), ("block", "Needs a choice"), ("note", "Notes")))
        self.kind.activated.connect(lambda _i: self._findings())
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search findings")
        self.search.setAccessibleName("Search findings")
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(lambda _t: self._findings())
        bar.addWidget(self.kind)
        bar.addWidget(self.search, 1)
        F.addLayout(bar)
        self.model = FindingsModel(self)
        self.view = setup_table(QTableView(), "Findings")
        self.view.setModel(self.model)
        self.view.selectionModel().currentRowChanged.connect(lambda now, _o: self._picked(now.row()))
        F.addWidget(self.view, 1)
        self.show_rows = QPushButton("Show these rows in the study table")
        self.show_rows.clicked.connect(self._rows_of_finding)
        F.addWidget(self.show_rows, 0, Qt.AlignLeft)
        self.tabs.addTab(fw, "Findings")
        cw = QWidget()
        C = QVBoxLayout(cw)
        C.addWidget(label("Choices you have confirmed. Rows left out are in the study table below.", "guide"))
        self.made = QListWidget()
        self.made.setAccessibleName("Your choices")
        self.made.setWordWrap(True)
        self.made.currentRowChanged.connect(lambda i: self.back.setEnabled(i >= 0))
        C.addWidget(self.made, 1)
        self.back = QPushButton("Take back this choice")
        self.back.setEnabled(False)
        self.back.clicked.connect(self._take_back)
        C.addWidget(self.back, 0, Qt.AlignLeft)
        self.tabs.addTab(cw, "Your choices")
        top.addWidget(self.tabs)
        self.box = DecisionBox(ctl)
        self.box.go_to.connect(self.go_to)
        top.addWidget(section_scroll(self.box, 300))
        top.setStretchFactor(0, 1)
        top.setStretchFactor(1, 1)
        top.setSizes([600, 600])
        self.split.addWidget(top)
        # ---- all rows ----
        bw = QWidget()
        B = QVBoxLayout(bw)
        B.setContentsMargins(0, 0, 0, 0)
        holder = QWidget()
        flow = FlowLayout(holder)
        self.rows_kind = combo("Show rows", [(k, t) for k, t, _s in ROW_FILTERS])
        self.rows_kind.activated.connect(lambda _i: self._filter_rows())
        self.rows_search = QLineEdit()
        self.rows_search.setPlaceholderText("Search study or reason")
        self.rows_search.setAccessibleName("Search study or reason")
        self.rows_search.setClearButtonEnabled(True)
        self.rows_search.setMinimumWidth(200)
        self.wait = QTimer(self)
        self.wait.setSingleShot(True)
        self.wait.setInterval(200)
        self.wait.timeout.connect(lambda: self.table.model_.set_query(self.rows_search.text()))
        self.rows_search.textChanged.connect(lambda _t: self.wait.start())
        self.leave = QPushButton("Leave out selected rows…")
        self.leave.clicked.connect(self._leave_out)
        self.again = QPushButton("Include selected rows again")
        self.again.clicked.connect(self._include)
        for w in (label("All rows", "metaHead"), self.rows_kind, self.rows_search, self.leave, self.again):
            if hasattr(w, "setWordWrap"):
                w.setWordWrap(False)
            flow.addWidget(w)
        B.addWidget(holder)
        self.table = StudyTable("All rows with state and reason")
        self.table.selectionModel().selectionChanged.connect(lambda *_: self._row_buttons())
        B.addWidget(self.table, 1)
        self.split.addWidget(bw)
        self.split.setStretchFactor(0, 3)
        self.split.setStretchFactor(1, 2)
        self.split.setSizes([430, 170])

    # ---- loading -------------------------------------------------------------------------------------------------------------
    def load(self) -> None:
        ck, ref = self.ctl.check()
        if ck is None:
            say(self.summary, "Open a dataset first." if ref is None else
                f"The table cannot be checked yet. {ref.reason}: {names_of(ref)}. Go back to the Map step.")
        else:
            c = ck.counts
            filtered = c["imported_rows"] - c["rows_after_filters"]
            parts = [f"{c['imported_rows']} rows", f"{ck.k} included"]
            parts += [f"{n} {text}" for n, text in (
                (c[CK.HELD], "waiting for your choice"), (c[CK.EXCLUDED] - filtered, "left out by you"),
                (filtered, "left out by a filter"), (c[CK.NO_CONTRIBUTION], "without information for this measure")) if n]
            n = len(ck.blockers())
            say(self.summary, ", ".join(parts) + ". " + (
                "All findings are solved. The analysis can run." if not n else
                f"{n} {'finding needs' if n == 1 else 'findings need'} your choice before the analysis can run."))
        self.table.set_check(ck)
        self._filter_rows()
        self._findings()
        self.made.clear()
        self._made = D.made(self.ctl.syn)
        self.made.addItems([t for t, _kw in self._made])
        self.back.setEnabled(False)
        self.tabs.setTabText(0, f"Findings ({len(ck.issues) if ck else 0})")
        self.tabs.setTabText(1, f"Your choices ({len(self._made)})")
        self._row_buttons()

    def _findings(self) -> None:
        ck, _ref = self.ctl.check()
        self.model.set_issues(ck.issues if ck else [], self.ctl.syn, self.kind.currentData(), self.search.text())
        self.view.resizeColumnToContents(0)
        self.view.setColumnWidth(1, 330)
        if self.model.rowCount():
            self.view.selectRow(0)
        else:
            self._picked(-1)

    def _picked(self, i: int) -> None:
        ck, _ref = self.ctl.check()
        issue = self.model.shown[i] if 0 <= i < len(self.model.shown) else None
        self.show_rows.setEnabled(bool(issue and issue.rows))
        self.box.show(issue, ck)
        if issue is not None and issue.rows:
            self.table.go_to(issue.rows[0])

    def select_issue(self, rid: str) -> bool:
        i = next((i for i, x in enumerate(self.model.shown) if x.rid == rid), -1)
        if i >= 0:
            self.view.selectRow(i)
        return i >= 0

    def _rows_of_finding(self) -> None:
        issue = self.box.issue
        if issue is None:
            return
        want = set(issue.rows)
        self.rows_kind.setCurrentIndex(0)
        self.rows_search.clear()
        self.table.model_.set_only_rows([i for i, r in enumerate(self.table.check.rows) if r.row in want])
        self.table.selectAll()
        self.table.setFocus()

    # ---- rows ------------------------------------------------------------------------------------------------------------------
    def _filter_rows(self) -> None:
        self.table.show_states(next(s for k, _t, s in ROW_FILTERS if k == self.rows_kind.currentData()))

    def _row_buttons(self) -> None:
        ck, rows = self.table.check, set(self.table.rows())
        state = {r.row: r.state for r in ck.rows if r.row in rows} if ck and rows else {}
        mine = {d.row for d in self.ctl.syn.decisions}
        self.leave.setEnabled(any(s != CK.EXCLUDED for s in state.values()))
        self.again.setEnabled(bool(rows & mine))

    def _leave_out(self) -> None:
        self.box.show(None, self.table.check, self.table.rows())
        self.box.reason.setFocus()

    def _include(self) -> None:
        self.ctl.set(D.include_again(self.ctl.syn, self.table.rows()), "decision")

    def _take_back(self) -> None:
        i = self.made.currentRow()
        if i >= 0:
            self.change(**self._made[i][1])
