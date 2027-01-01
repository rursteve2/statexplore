"""Guided Assistant, v1.6.0 tab (workstream J): questions of analysis.assistant_v160 as real widgets.

"Open in <workspace>…" asks for confirmation, records the advice in the project (project.settings["assistant_log"],
rule set v160-1) and only SHOWS the workspace: nothing is preselected, selected or fitted (D19 -- the user chooses the
variables and options there). "Learn about this method…" opens the method's Teaching Studio 2.0 lesson labelled as a
recommendation (no analysis has been run). The inherited questions of the first tab are unchanged.
"""
from __future__ import annotations

import html

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QButtonGroup, QGroupBox, QHBoxLayout, QLabel, QMessageBox, QPushButton, QRadioButton, QScrollArea, QVBoxLayout,
    QWidget,
)

from ...analysis import assistant_v160 as AV


class _Box(QGroupBox):
    def __init__(self, q: AV.Question, on_change) -> None:
        super().__init__(q.text)
        self.q = q
        lay = QVBoxLayout(self)
        self.group = QButtonGroup(self)
        self.buttons: dict[str, QRadioButton] = {}
        for value, label in q.choices:
            b = QRadioButton(label)
            b.setAccessibleName(f"{q.text} {label}")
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
        return next((v for v, b in self.buttons.items() if b.isChecked()), None)

    def set_value(self, value) -> None:
        self.group.setExclusive(False)
        for v, b in self.buttons.items():
            b.blockSignals(True)
            b.setChecked(v == value)
            b.blockSignals(False)
        self.group.setExclusive(True)


def card(page, r: AV.Recommendation, on_open, on_learn) -> QGroupBox:
    """A recommendation card (also used for the supplements on the inherited tab)."""
    box = QGroupBox(f"{r.title}  [{r.target.page}]")
    lay = QVBoxLayout(box)

    def ul(items) -> str:
        return "<ul>" + "".join(f"<li>{html.escape(x)}</li>" for x in items) + "</ul>" if items else " -"

    alts = [f"{t} [{a.page}]: {why}" for a, t, why in r.alternatives]
    lab = QLabel(f"<b>When:</b> {html.escape(r.when)}<br><b>Why:</b> {html.escape(r.reason)}"
                 f"<br><b>Estimand:</b> {html.escape(r.estimand)}"
                 f"<br><b>Assumptions:</b>{ul(r.assumptions)}<b>Limitations:</b>{ul(r.limitations)}"
                 f"<b>Alternatives:</b>{ul(alts)}" + (f"<b>Not offered (refused with a reason):</b>{ul(r.not_offered)}"
                                                       if r.not_offered else ""))
    lab.setWordWrap(True)
    lab.setTextFormat(Qt.RichText)
    lab.setTextInteractionFlags(Qt.TextSelectableByMouse)
    lay.addWidget(lab)
    b = QPushButton(f"Open {r.target.page}…")
    b.setToolTip("Shows the workspace after you confirm; nothing is preselected or fitted.")
    b.clicked.connect(lambda _c=False, t=r.target: on_open(t))
    lay.addWidget(b, 0, Qt.AlignLeft)
    lb = QPushButton("Learn about this method…")
    lb.setToolTip("Open the Teaching Studio 2.0 lesson for this RECOMMENDED method (nothing has been run).")
    lb.setAccessibleName(f"Learn about {r.title}")
    lb.clicked.connect(lambda _c=False, t=r.target, ti=r.title: on_learn(t, ti))
    lay.addWidget(lb, 0, Qt.AlignLeft)
    page.open_buttons.append((b, r.target))
    page.learn_buttons.append((lb, r.target))
    return box


def learn(state, t: AV.Target, title: str = "") -> None:
    from ..teach_link import LessonRequest

    sig = getattr(state, "show_lesson", None)
    if sig is not None:
        sig.emit(LessonRequest("Guided Assistant", None, [t.route] if t.route else [], title=title,
                               mode="recommendation"))


def open_target(page, state, t: AV.Target, answers: dict, advice: AV.Advice | None, av=AV) -> bool:
    """Confirm, record (rule set v160-1, or `av`'s rule set: v1.7.0 tab), then show the workspace. Nothing is
    preselected or fitted."""
    av.validate_target(t)
    ctx = state.context()
    pre = bool(getattr(av, "PRESELECT", False) and t.key)          # v1.9.0: the analysis is selected, still nothing is fitted
    what = (f"Open {t.page} with the recommended analysis selected?\n\nNothing is fitted: you choose the " if pre else
            f"Open {t.page}?\n\nNothing is selected or fitted: you choose the ")
    if QMessageBox.question(page, "Open workspace", what +
                            "variables and options there and run the analysis yourself.") != QMessageBox.Yes:
        return False
    from ..isolation import live

    if state.project is not None and not live(state, ctx):
        QMessageBox.information(page, "Guided Assistant", "Nothing was opened or recorded: another project was opened "
                                "while the question was open.")
        return False
    if state.project is not None:
        state.project.settings.setdefault(av.LOG_KEY, []).append(av.record(answers, advice or av.recommend(answers), t))
        state.dirty = True
    state.open_preconfigured.emit(t.page, {"page": t.page, "key": t.key if pre else "", "estimator": ""})
    return True


class V160AssistantPanel(QWidget):
    AV = AV            # the rule-set module (v1.7.0: a subclass uses analysis.assistant_v170)
    INTRO = ("Questionnaires, reliability, agreement, factor structure, structured mixed and longitudinal models, "
             "multilevel mediation, power planning and multiple imputation (rule set {v}). Fixed offline rules; the "
             "data are not read and nothing is fitted or selected for you.")

    def __init__(self, state) -> None:
        super().__init__()
        AV = self.AV       # noqa: N806
        self.state = state
        self.advice = AV.recommend({})
        self.open_buttons: list = []
        self.learn_buttons: list = []
        intro = QLabel(self.INTRO.format(v=AV.RULESET_VERSION))
        intro.setWordWrap(True)
        qwrap = QWidget()
        ql = QVBoxLayout(qwrap)
        self.boxes: dict[str, _Box] = {}
        for q in self.AV.QUESTIONS.values():
            b = _Box(q, self._refresh)
            b.setVisible(False)
            self.boxes[q.key] = b
            ql.addWidget(b)
        ql.addStretch()
        qs = QScrollArea()
        qs.setWidgetResizable(True)
        qs.setWidget(qwrap)
        left = QWidget()
        ll = QVBoxLayout(left)
        ll.setContentsMargins(0, 0, 0, 0)
        ll.addWidget(qs, 1)
        row = QHBoxLayout()
        self.reset_btn = QPushButton("Start over")
        self.reset_btn.clicked.connect(self.reset)
        row.addWidget(self.reset_btn)
        row.addStretch()
        ll.addLayout(row)
        self.result_wrap = QWidget()
        self.rlay = QVBoxLayout(self.result_wrap)
        rs = QScrollArea()
        rs.setWidgetResizable(True)
        rs.setWidget(self.result_wrap)
        # a box layout, not a QSplitter: the page's main splitter (main_window.PANEL_PAGES, EXT-A5-05) stays the
        # inherited tab's one
        body = QHBoxLayout()
        body.addWidget(left, 2)
        body.addWidget(rs, 3)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(intro)
        lay.addLayout(body, 1)
        self._refresh()

    def _raw(self) -> dict:
        return {k: b.value() for k, b in self.boxes.items() if b.value() is not None}

    def answers(self) -> dict:
        raw = self._raw()
        return {k: raw[k] for k in self.AV.path(raw) if k in raw}

    def answer(self, key: str, value) -> None:
        self.boxes[key].set_value(value)
        self._refresh()

    def reset(self) -> None:
        for b in self.boxes.values():
            b.set_value(None)
        self._refresh()

    def _refresh(self) -> None:
        on = set(self.AV.path(self._raw()))
        for k, b in self.boxes.items():
            b.setVisible(k in on)
        self.advice = self.AV.recommend(self.answers())
        while self.rlay.count():
            it = self.rlay.takeAt(0)
            if it.widget():
                it.widget().deleteLater()
        self.open_buttons, self.learn_buttons = [], []
        adv = self.advice
        self.status_label = QLabel(f"<b>{html.escape('Next question' if adv.status == 'incomplete' else adv.reason)}</b>")
        self.rlay.addWidget(self.status_label)
        if adv.status == "incomplete":
            self.rlay.addWidget(_text("Please answer: " + "; ".join(html.escape(q.text) for q in adv.questions)))
        elif adv.status == "clarify":
            self.rlay.addWidget(_text(html.escape(adv.reason)))
        for r in adv.recommendations:
            self.rlay.addWidget(card(self, r, self.open_target, lambda t, ti: learn(self.state, t, ti)))
        if adv.status == "recommend":
            self.rlay.addWidget(_text("<b>Why</b><ul>" + "".join(f"<li>{html.escape(x)}</li>" for x in adv.rationale)
                                      + "</ul>"))
        self.rlay.addWidget(_text("<b>What the assistant does not do</b><ul>"
                                  + "".join(f"<li>{html.escape(x)}</li>" for x in adv.caveats) + "</ul>"))
        self.rlay.addStretch()

    def open_target(self, t: AV.Target) -> bool:
        return open_target(self, self.state, t, self.answers(), self.advice, self.AV)


def _text(rich: str) -> QLabel:
    lab = QLabel(rich)
    lab.setWordWrap(True)
    lab.setTextFormat(Qt.RichText)
    lab.setTextInteractionFlags(Qt.TextSelectableByMouse)
    return lab


class V170AssistantPanel(V160AssistantPanel):
    """v1.7.0 (integ): CFA / SEM questions, rule set v170-1 (analysis.assistant_v170); same widgets and confirmation /
    recording / "Learn about this method" behaviour as the v1.6.0 tab."""
    from ...analysis import assistant_v170 as AV       # noqa: N814
    INTRO = ("Confirmatory factor analysis, path and structural equation models, mediation and measurement invariance "
             "(rule set {v}). Fixed offline rules; the data are not read and no model is built, fitted or selected "
             "for you.")


class V180AssistantPanel(V160AssistantPanel):
    """v1.8.0: meta-analysis questions, rule set v180-1 (analysis.assistant_v180). A kind of evidence synthesis that is not
    offered shows its reason and a button to the lesson about it."""
    from ...analysis import assistant_v180 as AV       # noqa: N814
    INTRO = ("Meta-analysis: combining one result per study (rule set {v}). Fixed offline rules; the data are not read and no "
             "model is chosen or fitted for you.")

    def _refresh(self) -> None:
        super()._refresh()
        self.why_btn = None
        if self.advice.status != "unsupported":
            return
        self.status_label.setWordWrap(True)
        self.why_btn = QPushButton("Learn why this is not offered…")
        self.why_btn.clicked.connect(lambda _c=False: self._learn_unsupported())
        self.rlay.insertWidget(1, self.why_btn, 0, Qt.AlignLeft)

    def unsupported_lesson(self) -> str:
        return self.AV.UNSUPPORTED_LESSON

    def _learn_unsupported(self) -> None:
        from ..teach_link import LessonRequest

        sig = getattr(self.state, "show_lesson", None)
        if sig is not None:
            sig.emit(LessonRequest("Guided Assistant", None, [], title="Not available", lesson_id=self.unsupported_lesson(),
                                   mode="recommendation"))


class V190AssistantPanel(V180AssistantPanel):
    """v1.9.0: time to an event, counts and diagnostic accuracy, rule set v190-1 (analysis.assistant_v190). Opens the Analysis Builder with the recommended
    analysis selected."""
    from ...analysis import assistant_v190 as AV       # noqa: N814
    INTRO = ("Time to an event, counts with many zeros, and diagnostic accuracy (rule set {v}). Fixed offline rules; the data are not read "
             "and nothing is fitted for you.")

    def unsupported_lesson(self) -> str:
        return self.AV.UNSUPPORTED_LESSONS.get(self.answers().get("topic"), self.AV.UNSUPPORTED_LESSON)
