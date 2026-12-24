"""Synchronized model syntax: the foundation's canonical allowlist text of the current model (analysis.sem.syntax.emit).

Edits are parsed only when the user applies them (button or Ctrl+Return); the text is never executed and never reaches
R (R sees generated code with safe identifiers only). A refused parse / validation keeps the previous valid model and
shows the typed reason (id, reason, detail with line / column, supported alternative); the typed text stays in the
editor so it can be corrected, and "Revert" restores the model's text.
"""
from __future__ import annotations

import html
from typing import Any

from PySide6.QtGui import QFont, QKeySequence, QShortcut
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPlainTextEdit, QPushButton, QVBoxLayout, QWidget

from ...analysis.sem.refusals import SemRefused
from ...analysis.sem.syntax import emit

HELP = ("Allowlist syntax (a documented subset of lavaan): F =~ x1 + x2 (factor), y ~ x (regression), y ~ 1 "
        "(intercept), x1 ~~ x2 (covariance), modifiers 0.5*x / NA*x / a*x (label) / start(0.7)*x / c(a, b)*x, "
        "ind := a*b, a == b. Names: letters, digits, '.', '_' or `back-quoted`. Nothing here is run as R code.")


def refusal_html(e: SemRefused) -> str:
    where = ""
    if e.facts.get("line") is not None:
        where = f" (line {e.facts['line']}" + (f", column {e.facts['column']}" if e.facts.get("column") else "") + ")"
    return (f"<b style='color:#b71c1c'>Not applied [{html.escape(e.rid)}]{html.escape(where)}:</b> "
            f"{html.escape(e.reason)}" + (f": {html.escape(e.detail)}" if e.detail else "")
            + f"<br><b>Supported alternative:</b> {html.escape(e.alternative)}"
            "<br>The previous valid model is unchanged.")


class SyntaxPanel(QWidget):
    def __init__(self, controller: Any):
        super().__init__()
        self.ctl = controller
        lay = QVBoxLayout(self)
        lay.setContentsMargins(4, 4, 4, 4)
        hint = QLabel(HELP)
        hint.setWordWrap(True)
        hint.setObjectName("hint")
        lay.addWidget(hint)
        self.editor = QPlainTextEdit()
        self.editor.setAccessibleName("Model syntax")
        f = QFont("Consolas")
        f.setStyleHint(QFont.Monospace)
        f.setPointSize(11)
        self.editor.setFont(f)
        self.editor.setPlaceholderText("A =~ a1 + a2 + a3\nB =~ b1 + b2 + b3\nB ~ A")
        self.editor.textChanged.connect(self._edited)
        lay.addWidget(self.editor, 1)
        row = QHBoxLayout()
        self.apply_btn = QPushButton("Apply syntax (Ctrl+Return)")
        self.apply_btn.clicked.connect(self.apply)
        self.revert_btn = QPushButton("Revert to model")
        self.revert_btn.clicked.connect(self.show_model)
        row.addWidget(self.apply_btn)
        row.addWidget(self.revert_btn)
        row.addStretch()
        lay.addLayout(row)
        self.status = QLabel("")
        self.status.setWordWrap(True)
        self.status.setAccessibleName("Syntax status")
        lay.addWidget(self.status)
        QShortcut(QKeySequence("Ctrl+Return"), self.editor, activated=self.apply)
        self._setting = False
        self.dirty = False

    def model_text(self) -> str:
        m = self.ctl.model
        return emit(m) if m is not None else ""

    def show_model(self) -> None:
        """Show the model's canonical text (after any model change, from any view)."""
        self._setting = True
        self.editor.setPlainText(self.model_text())
        self._setting = False
        self.dirty = False
        m = self.ctl.model
        self.status.setText(f"In sync with the model (hash {m.model_hash()[:12]})." if m is not None else
                            "No model yet: type a model and apply it, or use the builder / diagram.")

    def model_changed(self, source: str) -> None:
        """Follow a model change; typed text that was not applied is kept (never replaced silently) and labelled."""
        if source == "syntax" or not self.dirty:
            self.show_model()
            return
        if source in ("project", "new", "select"):
            self.show_model()
            self.status.setText("Unapplied syntax was discarded: another model version was opened.")
            return
        m = self.ctl.model
        self.status.setText(f"<b style='color:#8a5300'>Your unapplied syntax is kept, but the model changed in another "
                            f"view ({html.escape(source)}; now {m.model_hash()[:12] if m else 'empty'}).</b> Apply "
                            f"replaces the whole model with this text; Revert to model shows the model's text.")

    def _edited(self) -> None:
        if not self._setting:
            self.dirty = True
            self.status.setText("Edited: not applied yet (the model is unchanged until you apply).")

    def apply(self) -> bool:
        ok = self.ctl.edit_syntax(self.editor.toPlainText())
        if ok:
            self.show_model()
        return ok

    def show_refusal(self, e: SemRefused) -> None:
        self.status.setText(refusal_html(e))
