"""Guided Assistant workspace (Alpha.4 Milestone C-07): a step-by-step form over analysis.assistant.

Questions appear only when the current path needs them; recommendations show the reason, estimand, assumptions,
limitations and alternatives. "Open in ..." asks for confirmation and then only preselects the analysis in its workspace
(nothing is fitted). "Choose manually" always opens the Analysis Builder. Each opening is recorded in the project
(project.settings["assistant_log"]) with the answers, rationale, rule-set and registry versions.
"""
from __future__ import annotations

import html

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QButtonGroup, QCheckBox, QGroupBox, QHBoxLayout, QLabel, QMessageBox, QPushButton, QRadioButton, QScrollArea,
    QSplitter, QVBoxLayout, QWidget,
)

from ...analysis import assistant as A
from ..state import AppState

LOG_KEY = "assistant_log"


class _QuestionBox(QGroupBox):
    def __init__(self, q: A.Question, on_change) -> None:
        super().__init__(q.text)
        self.q = q
        lay = QVBoxLayout(self)
        self.buttons: dict[str, QRadioButton | QCheckBox] = {}
        self.group = None if q.multi else QButtonGroup(self)
        for value, label in q.choices:
            b = QCheckBox(label) if q.multi else QRadioButton(label)
            b.setAccessibleName(f"{q.text} {label}")
            if self.group is not None:
                self.group.addButton(b)
            b.toggled.connect(lambda _on: on_change())
            self.buttons[value] = b
            lay.addWidget(b)
        if q.help:
            h = QLabel(q.help)
            h.setWordWrap(True)
            h.setObjectName("hint")
            lay.addWidget(h)

    def value(self):
        on = [v for v, b in self.buttons.items() if b.isChecked()]
        if self.q.multi:
            return on
        return on[0] if on else None

    def set_value(self, value) -> None:
        vals = set(value if isinstance(value, (list, tuple, set, frozenset)) else [value])
        if self.group is not None:
            self.group.setExclusive(False)
        for v, b in self.buttons.items():
            b.blockSignals(True)
            b.setChecked(v in vals)
            b.blockSignals(False)
        if self.group is not None:
            self.group.setExclusive(True)


class AssistantPage(QWidget):
    def __init__(self, state: AppState):
        super().__init__()
        self.state = state
        self.advice: A.Advice = A.recommend({})
        self.open_buttons: list[tuple[QPushButton, A.Target]] = []
        self.learn_buttons: list[tuple[QPushButton, A.Target]] = []

        title = QLabel("Guided Analysis Assistant")
        title.setObjectName("pageTitle")
        intro = QLabel("Answer a few questions about your study. The assistant uses fixed offline rules (rule set "
                       f"{A.RULESET_VERSION}); it does not look at your data, does not fit anything and does not decide "
                       "for you.")
        intro.setWordWrap(True)

        qwrap = QWidget()
        self.qlay = QVBoxLayout(qwrap)
        self.boxes: dict[str, _QuestionBox] = {}
        for q in A.QUESTIONS.values():
            box = _QuestionBox(q, self._changed)
            box.setVisible(False)
            self.boxes[q.key] = box
            self.qlay.addWidget(box)
        self.qlay.addStretch()
        qscroll = QScrollArea()
        qscroll.setWidgetResizable(True)
        qscroll.setWidget(qwrap)

        btns = QHBoxLayout()
        self.reset_btn = QPushButton("Start over")
        self.reset_btn.clicked.connect(self.reset)
        self.manual_btn = QPushButton("Choose manually in Analysis Builder")
        self.manual_btn.setToolTip(A.MANUAL_ACCESS)
        self.manual_btn.clicked.connect(self.choose_manually)
        btns.addWidget(self.reset_btn)
        btns.addWidget(self.manual_btn)
        btns.addStretch()
        left = QWidget()
        ll = QVBoxLayout(left)
        ll.setContentsMargins(0, 0, 0, 0)
        ll.addWidget(qscroll, 1)
        ll.addLayout(btns)

        self.result_wrap = QWidget()
        self.rlay = QVBoxLayout(self.result_wrap)
        rscroll = QScrollArea()
        rscroll.setWidgetResizable(True)
        rscroll.setWidget(self.result_wrap)

        split = QSplitter(Qt.Horizontal)
        split.addWidget(left)
        split.addWidget(rscroll)
        split.setStretchFactor(0, 2)
        split.setStretchFactor(1, 3)
        lay = QVBoxLayout(self)
        lay.addWidget(title)
        lay.addWidget(intro)
        # v1.6.0 (J): a second, separately versioned rule set for the new method families; the inherited questions
        # (rule set c07-2) are the first tab, unchanged
        from PySide6.QtWidgets import QTabWidget

        from .assistant_v160 import V160AssistantPanel

        self.v160 = V160AssistantPanel(state)
        self.tabs = QTabWidget()
        self.tabs.addTab(split, "General analysis questions")
        self.tabs.addTab(self.v160, "Measurement, planning & multilevel (v1.6.0)")
        from .assistant_v160 import V170AssistantPanel     # v1.7.0: separately versioned CFA / SEM rule set v170-1

        self.v170 = V170AssistantPanel(state)
        self.tabs.addTab(self.v170, "CFA / SEM (v1.7.0)")
        from .assistant_v160 import V180AssistantPanel     # v1.8.0: separately versioned meta-analysis rule set v180-1

        self.v180 = V180AssistantPanel(state)
        self.tabs.addTab(self.v180, "Meta-analysis (v1.8.0)")
        from .assistant_v160 import V190AssistantPanel     # v1.9.0: separately versioned rule set v190-1

        self.v190 = V190AssistantPanel(state)
        self.tabs.addTab(self.v190, "Time, counts, accuracy (v1.9.0)")
        lay.addWidget(self.tabs, 1)
        self.supplement_buttons: list = []
        self._refresh()

    # ---- answers ------------------------------------------------------------------------------------------
    def answers(self) -> dict:
        """The answers of the questions currently on the path (hidden questions never count)."""
        out: dict = {}
        for key in A.path(self._raw()):
            v = self.boxes[key].value()
            if v not in (None, []):
                out[key] = v
        return out

    def _raw(self) -> dict:
        return {k: b.value() for k, b in self.boxes.items() if b.value() not in (None, [])}

    def answer(self, key: str, value) -> None:
        """Set one answer programmatically (tests, keyboard-free use)."""
        self.boxes[key].set_value(value)
        self._changed()

    def reset(self) -> None:
        for b in self.boxes.values():
            b.set_value([])
        self._changed()

    def _changed(self) -> None:
        self._refresh()

    # ---- display ------------------------------------------------------------------------------------------
    def _refresh(self) -> None:
        on_path = set(A.path(self._raw()))
        for k, b in self.boxes.items():
            b.setVisible(k in on_path)
        self.advice = A.recommend(self.answers())
        while self.rlay.count():
            it = self.rlay.takeAt(0)
            if it.widget():
                it.widget().deleteLater()
        self.open_buttons = []
        self.learn_buttons = []
        adv = self.advice
        head = {"incomplete": "Next question", "recommend": adv.reason, "clarify": "Clarification needed",
                "unsupported": "Not supported by the guided rules"}[adv.status]
        self.status_label = QLabel(f"<b>{html.escape(head)}</b>")
        self.rlay.addWidget(self.status_label)
        if adv.status == "incomplete":
            self.rlay.addWidget(self._text("Please answer: " + "; ".join(html.escape(q.text) for q in adv.questions)))
        elif adv.status in ("clarify", "unsupported"):
            self.rlay.addWidget(self._text(html.escape(adv.reason)))
        for r in adv.recommendations:
            self.rlay.addWidget(self._card(r))
        self._supplements(adv)
        if adv.status != "incomplete":
            why = "".join(f"<li>{html.escape(x)}</li>" for x in adv.rationale)
            self.rlay.addWidget(self._text(f"<b>Why</b><ul>{why}</ul>"))
        cav = "".join(f"<li>{html.escape(x)}</li>" for x in adv.caveats)
        self.rlay.addWidget(self._text(f"<b>What the assistant does not do</b><ul>{cav}</ul><i>{html.escape(adv.manual)}</i>"))
        self.rlay.addStretch()

    def _supplements(self, adv) -> None:
        """v1.6.0 (J): a v1.6.0 workspace for a question the c07-2 rules leave unsupported (advice unchanged)."""
        from ...analysis import assistant_v160 as AV
        from .assistant_v160 import card, learn, open_target

        sups = AV.supplements(self.answers(), adv) if hasattr(self, "v160") else []
        holder = type("H", (), {"open_buttons": [], "learn_buttons": []})()
        if sups:
            self.rlay.addWidget(self._text("<b>Available since v1.6.0</b> (outside the rule set above, which is kept "
                                           "unchanged): the following workspace handles this question."))
        for r in sups:
            self.rlay.addWidget(card(holder, r, lambda t: open_target(
                self, self.state, t, {"goal": "mixed", "outcome": self.answers().get("outcome")}, None),
                                     lambda t, ti: learn(self.state, t, ti)))
        self.supplement_buttons = holder.open_buttons

    @staticmethod
    def _text(rich: str) -> QLabel:
        lab = QLabel(rich)
        lab.setWordWrap(True)
        lab.setTextFormat(Qt.RichText)
        lab.setTextInteractionFlags(Qt.TextSelectableByMouse)
        return lab

    def _card(self, r: A.Recommendation) -> QGroupBox:
        box = QGroupBox(f"{r.title}  [{r.target.page}]")
        lay = QVBoxLayout(box)

        def ul(items) -> str:
            return "<ul>" + "".join(f"<li>{html.escape(x)}</li>" for x in items) + "</ul>" if items else " -"

        alts = [f"{a.title} [{a.target.page}]: {a.why}" for a in r.alternatives]
        lay.addWidget(self._text(
            f"<b>When:</b> {html.escape(r.when)}<br><b>Why:</b> {html.escape(r.reason)}"
            f"<br><b>Estimand:</b> {html.escape(r.estimand)}"
            f"<br><b>Assumptions:</b>{ul(r.assumptions)}<b>Limitations:</b>{ul(r.limitations)}"
            f"<b>Alternatives:</b>{ul(alts)}"))
        b = QPushButton(f"Open in {r.target.page}…")
        b.setToolTip("Preselects this analysis after you confirm; nothing is fitted.")
        b.clicked.connect(lambda _c=False, t=r.target: self.open_target(t))
        self.open_buttons.append((b, r.target))
        lay.addWidget(b, 0, Qt.AlignLeft)
        lb = QPushButton("Learn about this method…")
        lb.setToolTip("Open the Teaching Studio 2.0 lesson for this RECOMMENDED method (nothing has been run).")
        lb.setAccessibleName(f"Learn about {r.title}")
        lb.clicked.connect(lambda _c=False, t=r.target, ti=r.title: self.learn(t, ti))
        self.learn_buttons.append((lb, r.target))
        lay.addWidget(lb, 0, Qt.AlignLeft)
        return box

    def learn(self, t, title: str = "") -> None:
        """v1.5: a recommendation (not an executed analysis) opens its method lesson, labelled as a recommendation."""
        from ..teach_link import LessonRequest

        route = {"Analysis Builder": f"registry:{t.key}", "Mixed & Longitudinal Models":
                 (f"mixed:estimator={t.estimator}" if t.estimator == "gee" else f"mixed:family={t.key}"),
                 "Survey Analysis": f"survey:{t.key}"}.get(t.page, "")
        sig = getattr(self.state, "show_lesson", None)
        if sig is not None:
            sig.emit(LessonRequest("Guided Assistant", None, [route] if route else [], title=title,
                                   mode="recommendation"))

    # ---- actions --------------------------------------------------------------------------------------------
    def _confirm(self, title: str, text: str) -> bool:
        return QMessageBox.question(self, title, text) == QMessageBox.Yes

    def _log(self, chosen: A.Target | None) -> dict:
        entry = A.record(self.answers(), self.advice, chosen)
        p = self.state.project
        if p is not None:
            p.settings.setdefault(LOG_KEY, []).append(entry)
            self.state.dirty = True
        return entry

    def open_target(self, target: A.Target) -> bool:
        """Confirm, record, then ask the main window to show the target page with the analysis preselected."""
        A.validate_target(target)
        ctx = self.state.context()      # beta.2 systemic audit: the record goes to the project the advice was given in
        if not self._confirm("Open recommended analysis",
                             f"Open '{A.title_of(target)}' in {target.page} with it preselected?\n\nNothing is fitted: "
                             "you assign the variables, check the options and run it yourself."):
            return False
        from ..isolation import live

        if self.state.project is not None and not live(self.state, ctx):
            QMessageBox.information(self, "Guided Assistant", "Nothing was opened or recorded: another project was opened "
                                    "while the question was open.")
            return False
        self._log(target)
        self.state.open_preconfigured.emit(target.page, target.as_dict())
        return True

    def choose_manually(self) -> None:
        self._log(None)
        self.state.open_preconfigured.emit(A.BUILDER, {"page": A.BUILDER, "key": "", "estimator": ""})
