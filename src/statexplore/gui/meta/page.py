"""The Meta-analysis page: saved syntheses, six guided steps, and an advanced view that shows the same parts at once.

The panels exist once and are moved between the two views, so switching cannot change a setting. A panel is refreshed only
while it can be seen."""
from __future__ import annotations

from typing import Any

from PySide6.QtCore import Qt
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (QButtonGroup, QGroupBox, QHBoxLayout, QInputDialog, QLabel, QMessageBox, QPushButton, QSplitter,
                               QStackedWidget, QTabWidget, QVBoxLayout, QWidget)

from ..isolation import capture, still
from ..widgets.layout import FlowLayout, section_scroll
from . import wording as W
from .check_step import CheckPanel
from .controller import MetaController
from .define import DefinePanel
from .map_step import MapPanel
from .parts import STYLE, combo, label, say, status_label
from .results import ResultPanel
from .run_step import RunPanel
from .specify import SpecifyPanel


class MetaPage(QWidget):
    def __init__(self, state: Any):
        super().__init__()
        self.state = state
        self.ctl = MetaController(state, self)
        self.setStyleSheet(STYLE)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(4, 0, 4, 0)
        lay.setSpacing(5)
        top = QHBoxLayout()
        title = QLabel("Meta-analysis")
        title.setObjectName("pageTitle")
        top.addWidget(title)
        holder = QWidget()
        bar = FlowLayout(holder)
        self.slots = combo("Saved synthesis")
        self.slots.setMinimumContentsLength(22)
        self.slots.activated.connect(self._select)
        bar.addWidget(self.slots)
        self.btn: dict[str, QPushButton] = {}
        for key, text, tip, fn in (
                ("new", "New", "Start a new synthesis", self._new),
                ("copy", "Copy", "Copy this synthesis, for example to compare two definitions", self._copy),
                ("rename", "Rename…", "Give this synthesis another name", self._rename),
                ("delete", "Delete…", "Delete this synthesis; asks first", self._delete),
                ("undo", "Undo", "Take back the last change (Ctrl+Z)", self._undo),
                ("save", "Save project", "Save the project with all drafts, also with open findings", self._save)):
            b = QPushButton(text)
            b.setToolTip(tip)
            b.setAccessibleDescription(tip)
            b.clicked.connect(lambda _c=False, f=fn: f())
            bar.addWidget(b)
            self.btn[key] = b
        self.view_btn = QPushButton("Show all settings at once")
        self.view_btn.clicked.connect(lambda: self.set_view(not self.advanced))
        bar.addWidget(self.view_btn)
        top.addWidget(holder, 1)
        lay.addLayout(top)
        self.head = label("", "", "Present synthesis")
        lay.addWidget(self.head)
        self.refusal = status_label("Last refused change", "metaRefused")
        say(self.refusal, "")
        lay.addWidget(self.refusal)
        # ---- the panels, once ----
        self.define, self.map, self.check = DefinePanel(self.ctl), MapPanel(self.ctl), CheckPanel(self.ctl)
        self.specify, self.run, self.results = SpecifyPanel(self.ctl), RunPanel(self.ctl), ResultPanel(self.ctl)
        self.panels = dict(zip(W.STEPS, (self.define, self.map, self.check, self.specify, self.run, self.results)))
        self._old = set(W.STEPS)                 # panels that do not show the present state yet
        # ---- guided view ----
        self.views = QStackedWidget()
        lay.addWidget(self.views, 1)
        guided = QWidget()
        G = QVBoxLayout(guided)
        G.setContentsMargins(0, 0, 0, 0)
        step_bar = QWidget()
        steps = FlowLayout(step_bar)             # a second line instead of a wider window
        self.steps: dict[str, QPushButton] = {}
        group = QButtonGroup(self)
        for name in W.STEPS:
            b = QPushButton(name)
            b.setObjectName("step")
            b.setCheckable(True)
            b.clicked.connect(lambda _c=False, n=name: self.go(n))
            group.addButton(b)
            steps.addWidget(b)
            self.steps[name] = b
        G.addWidget(step_bar)
        self.stack = QStackedWidget()
        G.addWidget(self.stack, 1)
        self.hosts: dict[str, QVBoxLayout] = {}
        for name in W.STEPS:
            w = QWidget()
            hl = QVBoxLayout(w)
            hl.setContentsMargins(0, 0, 0, 0)
            self.hosts[name] = hl
            self.stack.addWidget(section_scroll(w) if name in ("Define", "Run") else w)
        nav = QHBoxLayout()
        self.back, self.next = QPushButton("Back"), QPushButton("Next")
        self.back.clicked.connect(lambda: self._move(-1))
        self.next.clicked.connect(lambda: self._move(1))
        nav.addWidget(self.back)
        nav.addWidget(self.next)
        nav.addStretch()
        G.addLayout(nav)
        self.views.addWidget(guided)
        # ---- advanced view: the same panels side by side ----
        self.adv = QSplitter(Qt.Horizontal)
        self.adv_hosts: dict[str, QVBoxLayout] = {}
        self.adv_left, self.adv_right = QTabWidget(), QTabWidget()
        right = QWidget()
        rl = QVBoxLayout(right)
        rl.setContentsMargins(0, 0, 0, 0)
        run_box = QGroupBox("Run")
        self.adv_hosts["Run"] = QVBoxLayout(run_box)
        rl.addWidget(run_box)
        rl.addWidget(self.adv_right, 1)
        for tabs, names in ((self.adv_left, ("Map", "Specify", "Define")), (self.adv_right, ("Check", "Interpret"))):
            for name in names:
                w = QWidget()
                self.adv_hosts[name] = QVBoxLayout(w)
                self.adv_hosts[name].setContentsMargins(0, 0, 0, 0)
                tabs.addTab(section_scroll(w), name)
            tabs.currentChanged.connect(lambda _i: self._load_visible())
        self.definition = label("", "", "The stored definition")
        self.definition.setTextInteractionFlags(Qt.TextSelectableByMouse | Qt.TextSelectableByKeyboard)
        self.adv_right.addTab(section_scroll(self.definition), "Definition")
        self.adv.addWidget(self.adv_left)
        self.adv.addWidget(right)
        self.adv.setSizes([640, 640])
        self.views.addWidget(self.adv)
        self.unread = status_label("Synthesis that cannot be read", "metaStale")
        holder3 = QWidget()
        U = QVBoxLayout(holder3)
        U.addWidget(self.unread)
        U.addStretch()
        self.views.addWidget(holder3)
        self.advanced = False
        self.step = "Define"
        self._place(self.hosts)
        # ---- wiring ----
        self.ctl.changed.connect(self._changed)
        self.ctl.slots_changed.connect(self._slots)
        self.ctl.refused.connect(lambda t: say(self.refusal, t, announce=True))
        self.ctl.run_changed.connect(self._bars)
        self.ctl.result_ready.connect(self._ready)
        for p in (self.check, self.run, self.results):
            p.go_to.connect(self.go)
        QShortcut(QKeySequence.Undo, self, activated=self._undo, context=Qt.WidgetWithChildrenShortcut)
        self._slots()
        self.go("Define")

    # ---- views -----------------------------------------------------------------------------------------------------------------
    def _place(self, hosts: dict[str, QVBoxLayout]) -> None:
        for name, p in self.panels.items():
            hosts[name].addWidget(p)             # moves the one panel; its settings stay untouched

    def set_view(self, advanced: bool) -> None:
        self.flush()
        if advanced != self.advanced:
            self.advanced = advanced
            self._place(self.adv_hosts if advanced else self.hosts)
            self.view_btn.setText("Show the guided steps" if advanced else "Show all settings at once")
            self.run.plan.setVisible(not advanced)
            self.run.plan_head.setVisible(not advanced)
            self.map.split.setOrientation(Qt.Vertical if advanced else Qt.Horizontal)
            self.specify.split.setOrientation(Qt.Vertical if advanced else Qt.Horizontal)
        if advanced:
            self.go(self.step)
        self._load_visible()
        self._bars()

    def go(self, name: str) -> None:
        self.flush()
        self.step = name
        if self.advanced:
            for tabs in (self.adv_left, self.adv_right):
                for i in range(tabs.count()):
                    if tabs.tabText(i) == name:
                        tabs.setCurrentIndex(i)
        else:
            self.stack.setCurrentIndex(W.STEPS.index(name))
            self.steps[name].setChecked(True)
            i = W.STEPS.index(name)
            self.back.setEnabled(i > 0)
            self.next.setEnabled(i < 5)
            self.next.setText(f"Next: {W.STEPS[i + 1]}" if i < 5 else "Next")
        self._load_visible()

    def _move(self, d: int) -> None:
        self.go(W.STEPS[max(0, min(5, W.STEPS.index(self.step) + d))])

    def flush(self) -> None:
        """Take over typed text before anything reads or replaces the synthesis."""
        self.define.flush()
        self.specify.flush()

    # ---- refreshing ---------------------------------------------------------------------------------------------------------------
    def _changed(self, source: str) -> None:
        self._old = set(W.STEPS)
        if source in ("project", "select"):
            self.results.chosen = False
            self.define.refresh()                # text typed for another synthesis must not reach this one
        self._load_visible()
        self._bars()
        if source == "decision" and self.isVisible():
            self.check.view.setFocus()           # the confirmed choice is gone; the next finding is selected

    def _shown(self) -> list[str]:
        if not self.advanced:
            return [self.step]
        return ["Run", *(t.tabText(t.currentIndex()) for t in (self.adv_left, self.adv_right))]

    def _load_visible(self) -> None:
        if not self.isVisible():
            return
        for name in self._shown():
            if name in self._old:
                self._old.discard(name)
                self.panels[name].refresh()
        if self.advanced:
            import json

            self.definition.setText(f"SHA-256 {self.ctl.syn.model_hash()}\n\n"
                                    + json.dumps(self.ctl.syn.to_dict(), indent=2, ensure_ascii=False))

    def showEvent(self, e: Any) -> None:  # noqa: N802
        super().showEvent(e)
        self._load_visible()
        self._bars()

    def _bars(self) -> None:
        """Header, step buttons and actions."""
        if not self.isVisible():
            return
        ctl = self.ctl
        x = ctl.broken
        self.views.setCurrentIndex(2 if x is not None else int(self.advanced))
        self.view_btn.setEnabled(x is None)
        if x is not None:
            self.head.setText("Read-only")
            self.unread.setText(f"The saved synthesis \"{x.name}\" cannot be read: {x.reason}\n\nIt stays in the project as it is. "
                                "You can delete it, or open the project with the version that saved it.")
            for key, b in self.btn.items():
                b.setEnabled(key in ("new", "delete", "save") and ctl.running is None)
            self.slots.setEnabled(ctl.running is None)
            return
        ck, ref = ctl.check()
        has, busy, ds = ctl.slot is not None, ctl.running is not None, ctl.dataset is not None
        if not ds:
            self.head.setText("Open a dataset with one row per study first.")
        else:
            r = ctl.result()
            st = ctl.status(r).state if r is not None else "none"
            tail = "running" if busy else {"none": "not analysed yet", "current": "result is current",
                                           "stale": "result is OUT OF DATE", "unfitted": "no result"}[st]
            self.head.setText(W.header(ctl.syn, ck.k if ck else None) + f"  |  {tail}")
        n = len(ck.blockers()) if ck else 0
        r = ctl.result()
        note = {"Map": "columns missing" if ref is not None else "",
                "Check": f"{n} open" if n else "", "Run": "running" if busy else "",
                "Interpret": "" if r is None else {"current": "current", "stale": "out of date",
                                                   "unfitted": "no result"}[ctl.status(r).state]}
        for i, (name, b) in enumerate(self.steps.items(), 1):
            b.setText(f"&{i}  {name}" + (f" ({note[name]})" if note.get(name) else ""))
        for key, on in (("new", ds), ("copy", has), ("rename", has), ("delete", has), ("undo", ctl.can_undo()),
                        ("save", ds)):
            self.btn[key].setEnabled(on and not (busy and key not in ("save", "rename")))
        self.slots.setEnabled((has or bool(ctl.unreadable())) and not busy)

    def _slots(self) -> None:
        self.slots.clear()
        st = self.ctl.store
        for s in st.slots if st else []:
            self.slots.addItem(s.name, s.id)
        for i, x in enumerate(self.ctl.unreadable()):
            self.slots.addItem(f"{x.name or 'Synthesis'} (cannot be read)", i)       # a number, not an id
        if self.ctl.broken is not None:
            self.slots.setCurrentIndex(self.slots.findData(self.ctl.unreadable().index(self.ctl.broken)))
        elif self.ctl.slot is not None:
            self.slots.setCurrentIndex(self.slots.findData(self.ctl.slot.id))
        else:
            self.slots.setCurrentIndex(-1)
            self.slots.setPlaceholderText("No synthesis yet")

    def _ready(self, _result: Any) -> None:
        self._old.add("Interpret")
        self.results.chosen = False
        self.go("Interpret")
        self._bars()

    # ---- actions --------------------------------------------------------------------------------------------------------------------
    def _select(self, _i: int) -> None:
        self.flush()
        data = self.slots.currentData()
        self.ctl.select_broken(data) if isinstance(data, int) else self.ctl.select(data)

    def _new(self) -> None:
        self.flush()
        self.ctl.new()
        self.go("Define")

    def _copy(self) -> None:
        self.flush()
        self.ctl.copy()

    def _undo(self) -> None:
        if self.ctl.running is None:
            self.flush()
            self.ctl.undo()

    def _rename(self) -> None:
        slot = self.ctl.slot
        name, ok = QInputDialog.getText(self, "Rename synthesis", "Name", text=slot.name)
        if ok and self.ctl.slot is slot:
            self.ctl.rename(name)

    def _delete(self) -> None:
        slot, ctx = self.ctl.slot, capture(self.state)
        if self.ctl.broken is not None:
            gone = self.ctl.broken
            a = QMessageBox.question(self, "Delete synthesis", f"Delete \"{gone.name}\"?\n\nThis version cannot read it, but "
                                     "another version may be able to. You cannot take this back.",
                                     QMessageBox.Yes | QMessageBox.Cancel, QMessageBox.Cancel)
            if a == QMessageBox.Yes and still(self.state, ctx) and self.ctl.broken is gone:
                self.ctl.delete_broken()
            return
        a = QMessageBox.question(self, "Delete synthesis", f"Delete \"{slot.name}\" with its definition and choices?\n\nResults that "
                                 "were calculated stay in the project. You can take this back with Undo until the next change.",
                                 QMessageBox.Yes | QMessageBox.Cancel, QMessageBox.Cancel)
        if a == QMessageBox.Yes and still(self.state, ctx) and self.ctl.slot is slot:
            self.ctl.delete()

    def _save(self) -> None:
        self.flush()
        save = getattr(self.window(), "save_project", None)
        if save is not None:
            save()

    # ---- main window hooks ------------------------------------------------------------------------------------------------------------
    @property
    def current(self) -> Any:
        """The shown result, for the links below the page (gui.integration)."""
        return self.results.result

    def form_state(self) -> dict[str, Any]:
        """Called before every save: takes over typed text. A project without a synthesis gets no entry from this page."""
        self.flush()
        if self.ctl.slot is None:
            raise LookupError("no synthesis: nothing to keep")
        return {"selected": self.ctl.slot.id, "step": self.step, "advanced": self.advanced}

    def restore_form(self, form: dict[str, Any]) -> None:
        self.ctl.select(str(form.get("selected", "")))
        self.set_view(bool(form.get("advanced")))
        if form.get("step") in W.STEPS:
            self.go(form["step"])
