"""EXT-A7-03: bind a page's transient output, worker completions and actions to the open project.

Thin helpers around the shared ``AppState.context()`` / ``is_current()`` token (no second mechanism):

- ``capture(state)`` at request time (Run / Compare / Draw ...);
- ``bound(state, ctx, fn)`` wraps a worker callback: it runs only while ``ctx`` still describes the open project,
  otherwise the completion is dropped (not shown, not added to the now-open project);
- ``live(state, ctx)`` guards an action on shown output independently of its button state.

Project identity is the boundary (switch / new / open / replacement, also with the same name or the same object).
A data / metadata change of the SAME project does not drop a completion: every page here records its results in the
project with their own data provenance, and code / bundles for a stored result are resolved against the exact data it
analysed (``export.historical.resolve``), never the data shown now. Pages whose output is not a stored result
(Visualization Studio drawings) withdraw it on a data change themselves."""
from __future__ import annotations

from typing import Any, Callable

STALE_NOTE = ("A computation started in the previously open project finished after the project changed: its output "
              "was discarded (not shown and not added to this project).")


def capture(state: Any):
    """The project context at request time (None for a state without project identity, e.g. a test stub)."""
    ctx = getattr(state, "context", None)
    return ctx() if callable(ctx) else None


def live(state: Any, ctx) -> bool:
    """True while ``ctx`` still describes the open project (data / metadata changes of that project allowed)."""
    if ctx is None:
        return not callable(getattr(state, "context", None))      # a stub without identity: nothing to compare
    return bool(state.is_current(ctx, data=False))


def bound(state: Any, ctx, fn: Callable[..., Any], on_stale: Callable[[], Any] | None = None) -> Callable[..., Any]:
    """``fn`` that only runs while ``ctx`` is the open project; otherwise ``on_stale`` (if given) runs instead."""
    def call(*args: Any) -> Any:
        if not live(state, ctx):
            if on_stale is not None:
                on_stale()
            return None
        return fn(*args)
    return call


def close_dialogs(*dialogs: Any) -> None:
    """Close non-modal result windows (tables, plots, report, details) that belong to the previous project."""
    for d in dialogs:
        if d is None:
            continue
        try:
            d.close()
        except RuntimeError:          # already deleted by Qt
            pass


# ---- beta.2 (BETA1-AUD-01..04 / systemic audit): requests bound across modal dialogs ------------------------------------

STALE_DIALOG_NOTE = ("Nothing was changed: the project or its data changed while the dialog was open (for example a "
                     "background import finished), so the choice made in it belongs to the previous state. Open the "
                     "dialog again.")


def still(state: Any, ctx, ds: Any = None) -> bool:
    """True while ``ctx`` (captured BEFORE a modal dialog / question) still describes exactly the open project AND its
    data / metadata revision, and - when given - ``ds`` is still the open dataset object. A modal ``exec()`` runs a
    nested event loop in which queued completions (a background import, a worker result) can change both."""
    if ctx is None:
        return not callable(getattr(state, "context", None))
    return bool(state.is_current(ctx, data=True)) and (ds is None or getattr(state, "dataset", None) is ds)


def confirm_still(parent: Any, title: str, state: Any, ctx, ds: Any = None, note: str = STALE_DIALOG_NOTE) -> bool:
    """``still`` with a controlled, visible refusal (never a silent drop and never an action on the new state)."""
    if still(state, ctx, ds):
        return True
    from PySide6.QtWidgets import QMessageBox

    QMessageBox.information(parent, title, note)
    return False
