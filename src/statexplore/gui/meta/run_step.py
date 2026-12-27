"""Step 5, Run: what will be calculated, an explicit Run, progress with elapsed time, Stop."""
from __future__ import annotations

import time
from typing import Any

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import QHBoxLayout, QProgressBar, QPushButton, QVBoxLayout

from . import wording as W
from .decisions import loo_time
from .parts import Panel, label, say, status_label


class RunPanel(Panel):
    go_to = Signal(str)

    def __init__(self, ctl: Any):
        super().__init__(ctl)
        lay = QVBoxLayout(self)
        self.plan_head = label("This will be calculated", "metaHead")
        lay.addWidget(self.plan_head)
        self.plan = label("", "metaBox", "Plan of the analysis")
        lay.addWidget(self.plan)
        row = QHBoxLayout()
        self.run = QPushButton("Run the analysis")
        self.run.setObjectName("primary")
        self.run.clicked.connect(lambda: self.ctl.run())
        self.stop = QPushButton("Stop")
        self.stop.setAccessibleDescription("Stops the running analysis. Nothing is recorded, and the draft stays as it is.")
        self.stop.clicked.connect(self.ctl.stop)
        self.solve = QPushButton("Go to Check")
        self.solve.clicked.connect(lambda: self.go_to.emit(self.solve.property("step")))
        self.bar = QProgressBar()
        self.bar.setRange(0, 0)
        self.bar.setTextVisible(False)
        self.bar.setAccessibleName("The analysis is running")
        self.bar.setMaximumWidth(220)
        for w in (self.run, self.stop, self.solve, self.bar):
            row.addWidget(w)
        row.addStretch()
        lay.addLayout(row)
        self.why = status_label("Why the analysis cannot run")
        lay.addWidget(self.why)
        self.clock = label("", "", "Progress")
        lay.addWidget(self.clock)
        self.message = status_label("Last run")
        say(self.message, "")
        lay.addWidget(self.message)
        lay.addStretch()
        self.tick = QTimer(self)
        self.tick.setInterval(500)
        self.tick.timeout.connect(self._time)
        ctl.run_changed.connect(self._state)
        ctl.run_message.connect(lambda t: say(self.message, t, announce=True))

    def _time(self) -> None:
        if self.ctl.running is not None:
            s = int(time.monotonic() - self.ctl.started)
            self.clock.setText(f"{self.ctl.stage}. Elapsed: {s // 60}:{s % 60:02d}")

    def _state(self) -> None:
        on = self.ctl.running is not None
        if on:
            say(self.message, "")
            self.tick.start()
        else:
            self.tick.stop()
        self.clock.setVisible(on)
        self.bar.setVisible(on)
        self.stop.setEnabled(on)
        why = self.ctl.why_not_run()
        focused = self.run.hasFocus()
        self.run.setEnabled(not why)
        self.run.setAccessibleDescription(why)
        self.run.setToolTip(why)
        if on and focused:
            self.stop.setFocus()                 # the keyboard focus does not get lost with the disabled button
        say(self.why, "" if on else why)
        ck, ref = self.ctl.check()
        step = "Map" if ref is not None else "Check"
        self.solve.setText(f"Go to {step}")
        self.solve.setProperty("step", step)
        self.solve.setVisible(bool(why) and not on and self.ctl.dataset is not None)
        self._time()

    def load(self) -> None:
        s = self.ctl.syn
        ck, _ref = self.ctl.check()
        if ck is None:
            self.plan.setText("The columns are not assigned yet.")
        else:
            name, text = W.MODEL_TEXT[s.model]
            lines = [f"{ck.k} studies. {W.estimand(s)}", f"{name}. {text}"]
            lines.append(f"Interval: {100 * s.level:g}%, "
                         + (W.low(W.TEST_TEXT[s.test]) if s.model == "random" else "normal limits") + ".")
            extra = [W.low(W.SENS_TEXT[x]) if x != "DL" else W.SENS_TEXT[x] for x in s.sensitivities] + [f"without {x.name}" for x in s.exclusion_sets]
            if extra:
                lines.append("Comparisons: " + "; ".join(extra) + ".")
            if s.moderator_type != "none" and ck.moderator.rows:
                kind = "Subgroups by" if s.moderator_type == "subgroup" else "Meta-regression on"
                lines.append(f"{kind} {s.columns['moderator']}." + ("" if ck.moderator.test else
                             " The test is not given: " + ck.moderator.withheld[0].text()))
            if s.leave_one_out and ck.k >= 3:
                lines.append(f"The analysis is repeated {ck.k} times, each time without one study"
                             + (f". This takes about {loo_time(ck.k)}." if ck.k > 100 else "."))
            if s.egger and not ck.egger_withheld:
                lines.append("Egger regression for small-study effects.")
            self.plan.setText("\n".join(lines))
        self._state()
