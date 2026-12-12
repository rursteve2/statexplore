"""Teaching Studio 2.0 analysis-linked entry ("Learn about this", T01 / OD10): one helper used by every result surface.

A request is bound to the EXACT stored result object shown on the surface (its id, kind and stored inputs) and to the
project context at click time (gui.isolation token). The Studio never refits, never reads the active project's other
data for it and drops the binding when the project changes. A surface without a stored result (Research Design,
Visualization Studio drawing, AMD search) passes its production routes instead; the Studio labels such lessons as
generic or route-level, never as "your result".
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable

from PySide6.QtWidgets import QPushButton

from . import isolation

LEARN_LABEL = "Learn about this…"
LEARN_HELP = ("Open the Teaching Studio 2.0 lesson for the result shown here (bound to this stored result; nothing is "
              "refitted). Without a result, the surface's general lesson opens.")


@dataclass
class LessonRequest:
    origin: str                              # main-window section name to return to
    result: Any = None                       # the stored AnalysisResult shown (None: surface-level request)
    routes: list[str] = field(default_factory=list)
    title: str = ""
    ctx: Any = None                          # isolation.capture(state) at click time
    lesson_id: str | None = None             # explicit lesson (e.g. from the assistant)
    mode: str = "result"                     # result | surface | recommendation


def learn_button(page: Any, origin: str, make: Callable[[], LessonRequest | None],
                 surface_routes: list[str] | None = None, surface_lesson: str | None = None) -> QPushButton:
    """A 'Learn about this' button for ``page``. ``make`` returns the request for the shown output (or None when
    nothing is shown: then a surface-level request with ``surface_routes`` is sent)."""
    btn = QPushButton(LEARN_LABEL)
    btn.setObjectName("learnAboutThis")
    btn.setToolTip(LEARN_HELP)
    btn.setAccessibleName(f"Learn about this result ({origin})")
    btn.setAccessibleDescription(LEARN_HELP)

    def go() -> None:
        state = page.state
        try:
            req = make()
        except Exception:                    # a surface must never fail because of the teaching link
            req = None
        if req is None:
            req = LessonRequest(origin, None, list(surface_routes or []), title=origin, lesson_id=surface_lesson,
                                mode="surface")
        if req.ctx is None:
            req.ctx = isolation.capture(state)
        sig = getattr(state, "show_lesson", None)
        if sig is not None:
            sig.emit(req)
    btn.clicked.connect(lambda *_: go())
    return btn


def result_request(page: Any, origin: str, result: Any, ctx: Any = None) -> LessonRequest | None:
    """A request for a stored result that is still live in the open project (else None: surface-level lesson)."""
    if result is None:
        return None
    state = page.state
    c = ctx if ctx is not None else isolation.capture(state)
    if c is not None and not isolation.live(state, c):
        return None
    return LessonRequest(origin, result, [], getattr(result, "title", ""), c, mode="result")
