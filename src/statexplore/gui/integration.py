"""v1.6.0 workstream J: one result-link bar for every registered v1.6.0 workspace ("Learn about this…" and
"Open in Visualization Studio"), attached by the main window after the page is built (no page file is edited).

The bar binds to the result the page SHOWS: the page's ``current`` result and its ``_ctx`` capture (the pattern every
v1.6.0 workspace follows: isolation.capture at request time, stale completions dropped). "Learn about this…" sends the
exact stored result to the Teaching Studio 2.0 (gui.teach_link.result_request: a result whose project is no longer open
falls back to the workspace's general lesson, labelled so; the Studio drops the link on every project change).
"Open in Visualization Studio" opens that result in the Studio, which draws it only from its verified typed record.
Without a shown result, the bar says so instead of guessing.
"""
from __future__ import annotations

from typing import Any

from PySide6.QtWidgets import QBoxLayout, QHBoxLayout, QLabel, QPushButton, QWidget

from . import isolation
from .teach_link import learn_button, result_request

# general lesson routes of each workspace (used when no stored result is shown)
SURFACE_ROUTES = {
    "Reliability": ["registry:rel_alpha"], "Agreement": ["registry:agree_kappa"], "Factor Analysis": ["registry:fa_efa"],
    "Structured Mixed Models": ["mixedstruct:builder"], "Longitudinal Growth & Covariance": ["long:curve"],
    "Multilevel Mediation & Moderation": ["registry:mlmed_mediation"], "Simulation Power": ["simpower:refit_lmm"],
    "Structured Model Discovery": ["amd:structured_search"], "Scale Development": ["scoring:definition"],
    "CFA / SEM": ["sem:cfa", "sem:latent", "sem:path"],          # v1.7.0 (integ): lessons method.SEM01 / SEM02
    "Meta-analysis": ["meta:binary", "meta:continuous", "meta:generic"],     # v1.8.0: lesson method.META01
}
NO_RESULT = "No stored result is shown in this workspace yet: run an analysis first."


def shown_result(page: Any) -> tuple[Any, Any]:
    """(result, ctx) the page shows now, or (None, None); a result of a project that is no longer open is None."""
    res, ctx = getattr(page, "current", None), getattr(page, "_ctx", None)
    if isinstance(res, tuple):                      # inherited pages keep (result, artifacts)
        res = res[0] if res else None
    if res is None or not hasattr(res, "kind"):
        return None, None
    state = page.state
    if ctx is not None and not isolation.live(state, ctx):
        return None, None
    proj = state.project
    if proj is None or not any(r is res or r.id == res.id for r in proj.results):
        return None, None
    return res, ctx


class ResultLinks(QWidget):
    def __init__(self, page: Any, title: str) -> None:
        super().__init__()
        self.page, self.title = page, title
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 2, 0, 0)
        self.learn_btn = learn_button(page, title, self._request, surface_routes=SURFACE_ROUTES.get(title, []))
        self.studio_btn = QPushButton("Open in Visualization Studio")
        self.studio_btn.setToolTip("Draw the result shown here in the Visualization Studio (from its verified typed "
                                   "record; nothing is refitted)")
        self.studio_btn.clicked.connect(self.open_in_studio)
        self.note = QLabel("")
        self.note.setObjectName("hint")
        self.note.setWordWrap(True)
        row.addWidget(self.learn_btn)
        row.addWidget(self.studio_btn)
        row.addWidget(self.note, 1)

    def _request(self):
        res, ctx = shown_result(self.page)
        return result_request(self.page, self.title, res, ctx) if res is not None else None

    def open_in_studio(self) -> bool:
        from ..viz import typed_viz as TV

        res, _ctx = shown_result(self.page)
        if res is None:
            self.note.setText(NO_RESULT)
            return False
        if not TV.has_panels(res):
            self.note.setText(f"This result ({res.kind}, status {res.status.value}) has nothing to draw in the Studio.")
            return False
        self.note.setText("")
        self.page.state.show_in_studio.emit(res)
        return True


def attach(page: Any, title: str) -> ResultLinks | None:
    """Add the bar at the bottom of a registered v1.6.0 workspace (only pages with a box layout)."""
    lay = page.layout() if hasattr(page, "layout") else None
    if not isinstance(lay, QBoxLayout):
        return None
    bar = ResultLinks(page, title)
    lay.addWidget(bar)
    page.result_links = bar
    return bar


# ---- entry points from inherited workspaces (02 / 07 integration: Screening, Research Design, AMD) ----------------------
# Each link only SHOWS the v1.6.0 workspace (nothing is transferred, preselected or fitted); the inherited page's own
# controls and outputs are unchanged (the bar is added below them by the main window).
RELATED = {
    "Research Design": [("Simulation Power", "Power of a clustered / longitudinal analysis by refitting it to simulated "
                         "data (Monte Carlo uncertainty, power curves), and precision planning for ICC, alpha, kappa and "
                         "limits of agreement.")],
    "Automated Model Discovery": [("Structured Model Discovery", "Compare a declared roster of random-effect, growth or "
                                   "residual-covariance structures for mixed models on the same sample and likelihood, "
                                   "with grouped / forward validation.")],
    "Statistical Screening": [("Structured Mixed Models", "Screening tests each association on independent rows; for "
                               "clustered or repeated outcomes (including counts and skewed positive outcomes) fit a "
                               "structured mixed model instead.")],
}


class RelatedWorkspaces(QWidget):
    def __init__(self, state: Any, origin: str, items: list[tuple[str, str]]) -> None:
        from .widgets.layout import FlowLayout

        super().__init__()
        self.state, self.origin = state, origin
        self.setObjectName("relatedWorkspaces")
        outer = QHBoxLayout(self)
        outer.setContentsMargins(0, 2, 0, 0)
        holder = QWidget()
        flow = FlowLayout(holder)
        lab = QLabel("Related v1.6.0 workspace:")
        lab.setObjectName("hint")
        flow.addWidget(lab)
        self.buttons: dict[str, QPushButton] = {}
        for title, why in items:
            b = QPushButton(f"Open {title}")
            b.setToolTip(why + " Nothing is transferred or fitted.")
            b.setAccessibleDescription(why)
            b.clicked.connect(lambda _c=False, t=title: self.open(t))
            self.buttons[title] = b
            flow.addWidget(b)
        outer.addWidget(holder, 1)

    def open(self, title: str) -> None:
        self.state.open_preconfigured.emit(title, {"page": title, "key": "", "estimator": ""})


def attach_related(page: Any, origin: str, available: set[str]) -> RelatedWorkspaces | None:
    items = [(t, why) for t, why in RELATED.get(origin, []) if t in available]
    lay = page.layout() if hasattr(page, "layout") else None
    if not items or not isinstance(lay, QBoxLayout):
        return None
    bar = RelatedWorkspaces(page.state, origin, items)
    lay.addWidget(bar)
    page.related_workspaces = bar
    return bar
