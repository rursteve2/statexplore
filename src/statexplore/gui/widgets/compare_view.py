"""Compare approaches dialog (B-03): choose the registered compatible approaches and the sample; nothing is fitted
until Run, and every fit becomes its own result."""
from __future__ import annotations

from PySide6.QtWidgets import (
    QButtonGroup, QCheckBox, QDialog, QDialogButtonBox, QGroupBox, QLabel, QRadioButton, QVBoxLayout, QWidget,
)

from ...analysis.approaches import group_of


class CompareDialog(QDialog):
    def __init__(self, result, parent: QWidget | None = None):
        super().__init__(parent)
        self.setWindowTitle(f"Compare approaches — {result.title}")
        hit = group_of(result.kind, result.inputs.get("options") or {})
        if hit is None:
            raise ValueError("no compatible approaches are registered for this analysis")
        self.group, me = hit
        lay = QVBoxLayout(self)
        intro = QLabel(f"<b>{self.group.label}</b><br>{self.group.relation}<br><i>Each approach is fitted again as "
                       "a new result; the original result is not changed. No approach is chosen and nothing is "
                       "ranked by p-value.</i>")
        intro.setWordWrap(True)
        lay.addWidget(intro)
        box = QGroupBox("Approaches")
        bl = QVBoxLayout(box)
        self.checks: list[tuple[QCheckBox, object]] = []
        for a in self.group.members:
            cb = QCheckBox(f"{a.label}" + ("  (the original method, refitted)" if a is me else ""))
            cb.setToolTip(a.estimand)
            cb.setChecked(True)               # lessons: newly offered items default to checked
            bl.addWidget(cb)
            self.checks.append((cb, a))
        lay.addWidget(box)
        sbox = QGroupBox("Sample")
        sl = QVBoxLayout(sbox)
        self.common = QRadioButton("Common eligible sample (default): rows complete for every approach")
        self.original = QRadioButton("Original samples: each approach on its own complete cases")
        self.common.setChecked(True)
        grp = QButtonGroup(self)
        for b in (self.common, self.original):
            grp.addButton(b)
            sl.addWidget(b)
        lay.addWidget(sbox)
        self.note = QLabel("")
        self.note.setObjectName("hint")
        self.note.setWordWrap(True)
        lay.addWidget(self.note)
        btns = QDialogButtonBox(QDialogButtonBox.Cancel)
        self.run_btn = btns.addButton("Fit and compare", QDialogButtonBox.AcceptRole)
        btns.accepted.connect(self.accept)
        btns.rejected.connect(self.reject)
        lay.addWidget(btns)
        for cb, _a in self.checks:
            cb.toggled.connect(self._sync)
        self._sync()

    def keys(self) -> list[tuple[str, tuple]]:
        return [(a.key, tuple(sorted(a.options.items()))) for cb, a in self.checks if cb.isChecked()]

    def mode(self) -> str:
        return "common" if self.common.isChecked() else "original"

    def _sync(self, *_) -> None:
        ok = len(self.keys()) >= 2
        self.run_btn.setEnabled(ok)
        self.note.setText("" if ok else "Choose at least two approaches.")
        self.run_btn.setToolTip("Fit the chosen approaches as new results" if ok else
                                "Unavailable: choose at least two approaches")
