"""Visible refusal reasons with stable ids (v1.5.0 A08, defect F140-AUD-T01).

A control that is disabled because something is refused / unavailable must never explain itself through its tooltip
alone (a tooltip is not reachable by keyboard and is never seen on a disabled control by many users). `RefusalNote` is
the one widget every page uses for that: a label placed next to / under the control that reads

    Unavailable: <human reason> [<ID>]

where <ID> is a stable id declared once in `core.registry.UI_REFUSALS` (an undeclared id is a programming error) or,
since v1.5.0, an MI capability id (`core.registry.refusal_id`). The
label is keyboard reachable (Tab focus, text selectable by keyboard), and both the label and the refused control carry
an accessible name and an accessible description stating the reason. The label hides itself when nothing is refused;
callers clear an entry (`allow`) or every entry (`reset`) on each state change (control enabled again, selection /
result change, project switch, cleared output), so a reason never outlives its state. Tooltips stay as they were.
"""
from __future__ import annotations

from typing import Any

from PySide6.QtCore import QEvent, Qt
from PySide6.QtWidgets import QAbstractButton, QLabel, QWidget

LEAD = "Unavailable"


def refusal_text(ref_id: str, reason: str, lead: str = LEAD) -> str:
    """The one wording of a refusal line ("Unavailable: <reason> [<ID>]"); the id must be declared in the registry."""
    from ...core.registry import refusal_id

    refusal_id(ref_id)          # a GUI id (UI_REFUSALS) or, since v1.5, an MI capability id; anything else raises
    return f"{lead}: {reason} [{ref_id}]"


def _control_name(control: QWidget) -> str:
    if isinstance(control, QAbstractButton):
        return control.text().replace("&&", "\0").replace("&", "").replace("\0", "&").rstrip("…").strip()
    return control.accessibleName() or control.objectName() or type(control).__name__


class RefusalNote(QLabel):
    """A visible, focusable 'Unavailable: <reason> [<ID>]' line for one or more refused controls.

    Entries are keyed (default key: the control). One entry shows "<lead>: <reason> [<ID>]"; several entries show one
    line each, prefixed with their `prefix` when given; several entries with the same reason and id are stated once."""

    def __init__(self, subject: str, parent: QWidget | None = None, *, lead: str = LEAD):
        super().__init__("", parent)
        self.subject, self.lead = subject, lead
        self._entries: dict[Any, tuple[str, str, str, QWidget | None]] = {}
        self._saved_desc: dict[Any, tuple[QWidget, str]] = {}
        self._want_visible = False
        self.setObjectName("hint")
        self.setWordWrap(True)
        self.setTextFormat(Qt.PlainText)
        self.setTextInteractionFlags(Qt.TextSelectableByMouse | Qt.TextSelectableByKeyboard)
        self.setFocusPolicy(Qt.StrongFocus)             # Tab reaches the reason (keyboard users, screen readers)
        self.setAccessibleName(f"{subject}: why unavailable")
        self.setVisible(False)

    # ---- state -----------------------------------------------------------------------------------------------------
    def refuse(self, ref_id: str, reason: str, control: QWidget | None = None, *, key: Any = None,
               prefix: str = "") -> str:
        """Show (or replace) the refusal of `control` / `key`; returns the line set as the control's description."""
        if not reason:
            raise ValueError(f"refusal {ref_id!r} without a reason")
        line = refusal_text(ref_id, reason, self.lead)
        k = key if key is not None else (control if control is not None else "_")
        self._entries[k] = (prefix, ref_id, reason, control)
        if control is not None:
            if k not in self._saved_desc:
                self._saved_desc[k] = (control, control.accessibleDescription())
            if not control.accessibleName():
                control.setAccessibleName(_control_name(control))
            control.setAccessibleDescription(line)
        self._sync()
        return line

    def allow(self, control: QWidget | None = None, *, key: Any = None, description: str | None = None) -> None:
        """Clear the refusal of `control` / `key` (it is available again, or its state changed)."""
        k = key if key is not None else (control if control is not None else "_")
        self._entries.pop(k, None)
        saved = self._saved_desc.pop(k, None)
        target = control if control is not None else (saved[0] if saved else None)
        if target is not None:
            if description is not None:
                target.setAccessibleDescription(description)
            elif saved is not None:
                target.setAccessibleDescription(saved[1])
        self._sync()

    def reset(self) -> None:
        """Clear every refusal shown by this note (project switch, cleared output, new selection)."""
        for k in list(self._entries) + [k for k in self._saved_desc if k not in self._entries]:
            self.allow(key=k)

    def ids(self) -> list[str]:
        return [e[1] for e in self._entries.values()]

    def line(self, control: QWidget | None = None, *, key: Any = None) -> str:
        k = key if key is not None else (control if control is not None else "_")
        e = self._entries.get(k)
        return refusal_text(e[1], e[2], self.lead) if e else ""

    def _sync(self) -> None:
        entries = list(self._entries.values())
        pairs = {(rid, why) for _p, rid, why, _c in entries}
        if len(pairs) == 1:
            rid, why = next(iter(pairs))
            if len(entries) == 1 and entries[0][0]:
                lines = [f"{entries[0][0]}: {why} [{rid}]"]
            else:
                lines = [refusal_text(rid, why, self.lead)]
        else:
            lines = []
            for prefix, rid, why, _c in entries:
                txt = f"{prefix}: {why} [{rid}]" if prefix else refusal_text(rid, why, self.lead)
                if txt not in lines:
                    lines.append(txt)
        text = "\n".join(lines)
        self.setText(text)
        self.setAccessibleDescription(text)
        self._want_visible = bool(text)
        self._apply_visibility()

    def _apply_visibility(self) -> None:
        if self.parentWidget() is not None:     # never a stray top-level window before the note is laid out
            self.setVisible(self._want_visible)

    def event(self, e: QEvent) -> bool:  # noqa: D401 - Qt override
        if e.type() == QEvent.ParentChange:
            self._apply_visibility()
        return super().event(e)


def place_below(control: QWidget, note: QWidget) -> None:
    """Insert `note` right after the layout row that holds `control` (its own box layout, or the sub-layout it sits in);
    appended to the control's parent layout when the row cannot be located."""
    from PySide6.QtWidgets import QBoxLayout, QFormLayout, QLayout

    root = control.parentWidget().layout() if control.parentWidget() is not None else None

    def find(lay: QLayout):
        for i in range(lay.count()):
            item = lay.itemAt(i)
            if item.widget() is control:
                return lay, i
            sub = item.layout()
            if sub is not None:
                if sub.indexOf(control) >= 0:
                    return lay, i
                hit = find(sub)
                if hit is not None:
                    return hit
        return None

    hit = find(root) if root is not None else None
    if hit is not None and isinstance(hit[0], QBoxLayout):
        hit[0].insertWidget(hit[1] + 1, note)
    elif hit is not None and isinstance(hit[0], QFormLayout):
        row = hit[0].getItemPosition(hit[1])[0]
        hit[0].insertRow(row + 1, note)
    elif root is not None:
        root.addWidget(note)
    else:
        raise ValueError("place_below: the control is not laid out")
