"""Step 4, Specify: model, interval, moderator, comparisons. The program states what is possible and why; it never picks an
option from the results."""
from __future__ import annotations

from typing import Any

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QButtonGroup, QCheckBox, QDialog, QDialogButtonBox, QFormLayout, QHBoxLayout,
                               QLineEdit, QListWidget, QPushButton, QRadioButton, QSplitter, QVBoxLayout, QWidget)

from ...analysis.meta.model import LOO_CONFIRM, SENSITIVITIES, ExclusionSet
from ..widgets.layout import section_scroll
from . import wording as W
from .decisions import loo_time
from .map_step import NONE
from .parts import DoubleSpin, Panel, combo, fill, label, pick, say, status_label
from .tables import PickerView, RowPicker


class SetDialog(QDialog):
    """A comparison without some studies: name, studies, reason. The main analysis stays as it is."""

    def __init__(self, parent: Any, ck: Any, names: set[str], seen: bool):
        super().__init__(parent)
        self.setWindowTitle("Comparison without some studies")
        self.resize(560, 520)
        self.names = names
        lay = QVBoxLayout(self)
        lay.addWidget(label("The main analysis does not change. The comparison is shown next to it, with your reason."))
        form = QFormLayout()
        self.name, self.reason = QLineEdit(), QLineEdit()
        self.name.setAccessibleName("Name of the comparison")
        self.reason.setAccessibleName("Reason")
        form.addRow("Name", self.name)
        form.addRow("Reason", self.reason)
        lay.addLayout(form)
        self.picker = RowPicker(self)
        self.picker.set_items([(r.row, [str(r.row), r.label]) for r in ck.included], ("Leave out", "Row", "Study"))
        self.picker.picked.connect(self._check)
        lay.addWidget(PickerView(self.picker, "Studies to leave out"), 1)
        self.post_hoc = QCheckBox("I decided this after seeing results")
        self.post_hoc.setChecked(seen)
        lay.addWidget(self.post_hoc)
        self.note = status_label("What is missing")
        lay.addWidget(self.note)
        self.box = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        self.box.accepted.connect(self.accept)
        self.box.rejected.connect(self.reject)
        lay.addWidget(self.box)
        for e in (self.name, self.reason):
            e.textChanged.connect(lambda _t: self._check())
        self._check()

    def _check(self) -> None:
        left = len(self.picker.items) - len(self.picker.on)
        why = ("Give a name." if not self.name.text().strip() else
               "This name is used already." if self.name.text().strip() in self.names else
               "Tick at least one study." if not self.picker.on else
               "At least two studies must remain." if left < 2 else
               "Write the reason." if not self.reason.text().strip() else "")
        say(self.note, why)
        self.box.button(QDialogButtonBox.Ok).setEnabled(not why)

    def value(self) -> ExclusionSet:
        picked = [(row, texts[1]) for row, texts in self.picker.items if row in self.picker.on]
        return ExclusionSet(self.name.text().strip(), tuple(r for r, _t in picked), self.reason.text().strip(),
                            self.post_hoc.isChecked(), tuple(t for _r, t in picked))


class SpecifyPanel(Panel):
    def __init__(self, ctl: Any):
        super().__init__(ctl)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        split = self.split = QSplitter(Qt.Horizontal)
        lay.addWidget(split)
        left, right = QWidget(), QWidget()
        L, R = QVBoxLayout(left), QVBoxLayout(right)
        # ---- model ----
        L.addWidget(label("Model", "metaHead"))
        L.addWidget(label("Choose from your question, before you see results. Q, I² and p values do not decide this.", "guide"))
        self.models: dict[str, QRadioButton] = {}
        self.model_group = QButtonGroup(self)
        for key, (name, text) in W.MODEL_TEXT.items():
            b = QRadioButton(name)
            b.setAccessibleDescription(text)
            b.toggled.connect(lambda on, k=key: self.change(model=k) if on else None)
            self.model_group.addButton(b)
            self.models[key] = b
            L.addWidget(b)
            L.addWidget(label(text, "guide"))
        self.model_note = status_label("Note on the model")
        L.addWidget(self.model_note)
        L.addWidget(label("Interval", "metaHead"))
        form = QFormLayout()
        form.setRowWrapPolicy(QFormLayout.WrapLongRows)
        self.test = combo("Interval method", W.TEST_TEXT.items())
        self.test.activated.connect(lambda _i: self.change(test=self.test.currentData()))
        form.addRow("Method", self.test)
        self.level = DoubleSpin()
        self.level.setRange(50, 99.9)
        self.level.setDecimals(1)
        self.level.setSuffix(" %")
        self.level.setKeyboardTracking(False)
        self.level.setAccessibleName("Confidence level")
        self.level.valueChanged.connect(lambda v: self.change(level=round(v / 100, 6)))
        form.addRow("Level", self.level)
        L.addLayout(form)
        self.test_note = label("", "guide")
        L.addWidget(self.test_note)
        # ---- moderator ----
        L.addWidget(label("Do the effects differ with a study feature?", "metaHead"))
        mod = QFormLayout()
        mod.setRowWrapPolicy(QFormLayout.WrapLongRows)
        self.mod_type = combo("Kind of comparison between studies", (
            ("none", "No"), ("subgroup", "Yes, subgroups"), ("continuous", "Yes, a number (meta-regression)")))
        self.mod_type.activated.connect(lambda _i: self.change(moderator_type=self.mod_type.currentData()))
        self.mod_col = combo("Column of the study feature")
        self.mod_col.activated.connect(self._mod_column)
        self.mod_ref = combo("Reference group")
        self.mod_ref.activated.connect(lambda _i: self.change(moderator_reference=self.mod_ref.currentText()))
        self.mod_center = QLineEdit()
        self.mod_center.setAccessibleName("Center of the study feature")
        self.mod_center.editingFinished.connect(self._center)
        self.mod_rows = {}
        for key, text, w in (("type", "Compare", self.mod_type), ("col", "Column", self.mod_col),
                             ("ref", "Reference group", self.mod_ref), ("center", "The intercept is at", self.mod_center)):
            head = label(text)
            head.setBuddy(w)
            mod.addRow(head, w)
            self.mod_rows[key] = (head, w)
        L.addLayout(mod)
        self.mod_note = status_label("What is possible with this study feature")
        L.addWidget(self.mod_note)
        L.addStretch()
        # ---- comparisons ----
        R.addWidget(label("Comparisons with other methods", "metaHead"))
        R.addWidget(label("They are shown next to the main result and never replace it.", "guide"))
        self.sens: dict[str, QCheckBox] = {}
        for key, text in W.SENS_TEXT.items():
            b = QCheckBox(text)
            b.toggled.connect(lambda _on: self.change(sensitivities=self._sens()))
            self.sens[key] = b
            R.addWidget(b)
        self.sens_note = label("", "guide")
        R.addWidget(self.sens_note)
        R.addWidget(label("Comparisons without some studies", "metaHead"))
        self.sets = QListWidget()
        self.sets.setAccessibleName("Comparisons without some studies")
        self.sets.setWordWrap(True)
        self.sets.setMaximumHeight(110)
        self.sets.currentRowChanged.connect(lambda i: self.drop.setEnabled(i >= 0))
        R.addWidget(self.sets)
        row = QHBoxLayout()
        self.add = QPushButton("Add a comparison…")
        self.add.clicked.connect(self._add_set)
        self.drop = QPushButton("Remove the selected one")
        self.drop.setEnabled(False)
        self.drop.clicked.connect(self._drop_set)
        row.addWidget(self.add)
        row.addWidget(self.drop)
        row.addStretch()
        R.addLayout(row)
        R.addWidget(label("Does one study decide the result?", "metaHead"))
        self.loo = QCheckBox("Repeat the analysis without each study in turn")
        self.loo.toggled.connect(lambda on: self.change(leave_one_out=on, leave_one_out_confirmed=False))
        R.addWidget(self.loo)
        self.loo_ok = QCheckBox("")
        self.loo_ok.toggled.connect(lambda on: self.change(leave_one_out_confirmed=on))
        R.addWidget(self.loo_ok)
        R.addWidget(label("Do small studies give other results?", "metaHead"))
        self.egger = QCheckBox("Egger regression")
        self.egger.toggled.connect(lambda on: self.change(egger=on))
        R.addWidget(self.egger)
        self.egger_note = status_label("When the Egger regression is possible")
        R.addWidget(self.egger_note)
        R.addWidget(label("Not available here: several study features at once, several effects per study, network "
                          "meta-analysis, and automatic correction for missing studies.", "guide"))
        R.addStretch()
        split.addWidget(section_scroll(left, 300))
        split.addWidget(section_scroll(right, 300))
        split.setSizes([600, 600])

    # ---- edits ---------------------------------------------------------------------------------------------------------------
    def _sens(self) -> tuple[str, ...]:
        return tuple(k for k in SENSITIVITIES if self.sens[k].isChecked())

    def _mod_column(self, _i: int) -> None:
        cols = {k: v for k, v in self.ctl.syn.columns.items() if k != "moderator"}
        name = self.mod_col.currentText()
        self.change(columns=cols if name == NONE else {**cols, "moderator": name})

    def _center(self) -> None:
        if self.loading:
            return
        try:
            v = float(self.mod_center.text().replace(",", "."))
        except ValueError:
            self.ctl.refused.emit("Not changed. Enter a number for the intercept.")
            self.refresh()
            return
        self.change(moderator_center=v)

    def flush(self) -> None:
        if self.mod_center.isModified() and self.ctl.syn.moderator_type == "continuous":
            self._center()

    def _add_set(self) -> None:
        ck, _ref = self.ctl.check()
        if ck is None:
            return
        d = SetDialog(self, ck, {x.name for x in self.ctl.syn.exclusion_sets}, self.ctl.seen_results())
        if d.exec() == QDialog.Accepted and self.ctl.check()[0] is ck:
            self.change(exclusion_sets=(*self.ctl.syn.exclusion_sets, d.value()))
        d.deleteLater()

    def _drop_set(self) -> None:
        i = self.sets.currentRow()
        if i >= 0:
            self.change(exclusion_sets=tuple(x for j, x in enumerate(self.ctl.syn.exclusion_sets) if j != i))

    # ---- loading --------------------------------------------------------------------------------------------------------------
    def load(self) -> None:
        s, ds = self.ctl.syn, self.ctl.dataset
        ck, _ref = self.ctl.check()
        self.models[s.model].setChecked(True)
        ratio = s.measure in ("RR", "OR")
        self.models["mh"].setEnabled(ratio or s.model == "mh")
        say(self.model_note, "" if ratio else "Mantel-Haenszel is available for risk ratios and odds ratios from counts only.")
        pick(self.test, s.test)
        self.test.setEnabled(s.model == "random")
        self.level.setValue(100 * s.level)
        self.test_note.setText("The method is used with random effects. A common effect has normal limits." if s.model != "random"
                               else "Modified Knapp-Hartung never makes the interval narrower than the basic one. A prediction "
                               "interval is added from five studies.")
        self._load_moderator(s, ds, ck)
        off = {"common"} if s.model == "common" else {s.test} if s.model == "random" else set(SENSITIVITIES)
        for k, b in self.sens.items():
            b.setChecked(k in s.sensitivities)
            b.setEnabled(k not in off or k in s.sensitivities)
        self.sens_note.setText("Mantel-Haenszel has no other variance or interval method here." if s.model == "mh" else
                               "The method of the main analysis is not offered again.")
        self.sets.clear()
        labels = {r.row: r.label for r in ck.rows} if ck else {}
        self.sets.addItems([f"{x.name}: without {W_list(list(x.labels) or [labels.get(r, f'row {r}') for r in x.rows])}. Reason: {x.reason}"
                            + (" (after seeing results)" if x.post_hoc else "") for x in s.exclusion_sets])
        self.sets.setVisible(bool(s.exclusion_sets))
        self.drop.setVisible(bool(s.exclusion_sets))
        self.drop.setEnabled(False)
        self.add.setEnabled(ck is not None and ck.k >= 3)
        k = ck.k if ck else 0
        self.loo.setChecked(s.leave_one_out)
        self.loo.setText("Repeat the analysis without each study in turn" + ("" if k >= 3 else " (needs three studies)"))
        self.loo_ok.setVisible(s.leave_one_out and k > LOO_CONFIRM)
        self.loo_ok.setText(f"Yes, repeat it {k} times. This takes about {loo_time(k)}")
        self.loo_ok.setChecked(s.leave_one_out_confirmed)
        why = [i.text() for i in ck.egger_withheld] if ck else ["Finish the Map step first."]
        self.egger.setChecked(s.egger)
        self.egger.setEnabled(not why or s.egger)
        say(self.egger_note, " ".join(why) or "Possible with these studies. An asymmetry can have many causes; it does not prove "
                                             "that studies are missing.")

    def _load_moderator(self, s: Any, ds: Any, ck: Any) -> None:
        kind = s.moderator_type
        names = [NONE, *(ds.names() if ds is not None else [])]
        if [self.mod_col.itemText(i) for i in range(self.mod_col.count())] != names:
            self.mod_col.clear()
            self.mod_col.addItems(names)
        pick(self.mod_type, kind)
        self.mod_col.setCurrentText(s.columns.get("moderator") or NONE)
        for key, on in (("col", kind != "none"), ("ref", kind == "subgroup"), ("center", kind == "continuous")):
            for w in self.mod_rows[key]:
                w.setVisible(on)
        fill(self.mod_center, f"{s.moderator_center:g}")
        p = ck.moderator if ck else None
        self.mod_ref.clear()
        if p is not None and p.kind == "subgroup" and p.groups:
            self.mod_ref.addItems(sorted(p.groups))
            self.mod_ref.setCurrentText(p.groups[0])
        if kind == "none":
            say(self.mod_note, "")
        elif not s.columns.get("moderator"):
            say(self.mod_note, "Choose the column of the study feature.")
        elif p is None:
            say(self.mod_note, "Finish the Map step first.")
        else:
            n = len(p.rows)
            text = [f"{n} studies have a value" + (f", {len(p.left_out)} do not." if p.left_out else ".")]
            if p.groups:
                text.append("Groups: " + ", ".join(f"{g} ({p.group_k[g]})" for g in p.groups[:12]) + ".")
            text.append(f"The test needs {p.needed} studies.")
            if p.test:
                text.append("It is possible." if s.test == "z" else       # normal limits have no degrees of freedom
                            f"It is possible, with {n - max(len(p.groups), 2)} degrees of freedom.")
            else:
                text += [i.text() for i in p.withheld]
            say(self.mod_note, " ".join(text))


def W_list(labels: list[str]) -> str:
    return ", ".join(labels[:5]) + (f" and {len(labels) - 5} more" if len(labels) > 5 else "")
