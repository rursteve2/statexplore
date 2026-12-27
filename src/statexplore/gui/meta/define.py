"""Step 1, Define: the question, the measure and what the number means."""
from __future__ import annotations

from typing import Any

from PySide6.QtWidgets import QFormLayout, QGridLayout, QLineEdit, QVBoxLayout

from .parts import Panel, combo, label, pick
from .wording import MEASURE_CHOICES, estimand

FIELDS = (("population", "Population", "Who was studied, for example adults in acute wards"),
          ("intervention", "Intervention", "What is compared, for example de-escalation training"),
          ("comparator", "Comparison", "What it is compared with, for example usual care"),
          ("outcome", "Outcome", "For example restrained at least once"),
          ("design", "Study designs", "For example randomized trials with two groups"),
          ("time_window", "Time", "For example 30 days"), ("unit", "Unit", "For example points on the scale; only for means"))
BETTER = (("", "Not stated"), ("lower", "Lower is better"), ("higher", "Higher is better"))


class DefinePanel(Panel):
    def __init__(self, ctl: Any):
        super().__init__(ctl)
        lay = QVBoxLayout(self)
        lay.addWidget(label("Write down the question before you look at results. These texts appear in the report. "
                            "If you change them later, an earlier result is marked as out of date.", "guide"))
        grid = QGridLayout()
        grid.setHorizontalSpacing(18)
        self.edits: dict[str, QLineEdit] = {}
        for i, (key, text, hint) in enumerate(FIELDS):
            e = QLineEdit()
            e.setPlaceholderText(hint)
            e.setAccessibleName(text)
            e.setAccessibleDescription(hint)
            e.editingFinished.connect(self.flush)
            e.textEdited.connect(self._typed)
            head = label(text)
            head.setBuddy(e)
            at = (i // 2 * 2, i % 2)
            grid.addWidget(head, *at)
            grid.addWidget(e, at[0] + 1, at[1])
            self.edits[key] = e
        self.better = combo("Which direction is better", BETTER)
        self.better.activated.connect(lambda _i: self.change(question=self._question()))
        grid.addWidget(label("Which direction is better"), 6, 1)
        grid.addWidget(self.better, 7, 1)
        lay.addLayout(grid)
        form = QFormLayout()
        form.setRowWrapPolicy(QFormLayout.WrapLongRows)
        self.measure = combo("Measure and kind of data", [(f"{k}:{m}", t) for k, m, t in MEASURE_CHOICES])
        self.measure.activated.connect(self._measure)
        form.addRow("Measure", self.measure)
        lay.addLayout(form)
        self.meaning = label("", "metaBox", "What the number means")
        lay.addWidget(self.meaning)
        self.notes = QLineEdit()
        self.notes.setPlaceholderText("Optional, for example the protocol number. Notes do not change a result")
        self.notes.setAccessibleName("Notes")
        self.notes.editingFinished.connect(self.flush)
        self.notes.textEdited.connect(self._typed)
        form2 = QFormLayout()
        form2.addRow("Notes", self.notes)
        lay.addLayout(form2)
        lay.addStretch()

    def _typed(self, _t: str) -> None:
        if self.ctl.dataset is not None:
            self.ctl.state.dirty = True          # typed text counts as unsaved before the field is left

    def _question(self) -> dict[str, str]:
        q = {k: e.text().strip() for k, e in self.edits.items()}
        q["better"] = self.better.currentData() or ""
        return {k: v for k, v in q.items() if v}

    def flush(self) -> None:
        fields = [*self.edits.values(), self.notes]
        if self.loading or self.ctl.dataset is None or not any(e.isModified() for e in fields):
            return                               # nothing typed: never write back what this panel happens to show
        kw: dict[str, Any] = {}
        if self._question() != dict(self.ctl.syn.question):
            kw["question"] = self._question()
        if self.notes.text().strip() != self.ctl.syn.notes:
            kw["notes"] = self.notes.text().strip()
        for e in fields:
            e.setModified(False)
        if kw:
            self.change(**kw)

    def _measure(self, _i: int) -> None:
        kind, measure = self.measure.currentData().split(":")
        self.flush()
        self.change(kind=kind, measure=measure)

    def load(self) -> None:
        s = self.ctl.syn
        for k, e in self.edits.items():
            e.setText(s.question.get(k, ""))     # also clears the mark "typed"
        self.notes.setText(s.notes)
        pick(self.better, s.question.get("better", ""))
        pick(self.measure, f"{s.kind}:{s.measure}")
        self.meaning.setText(estimand(s))
