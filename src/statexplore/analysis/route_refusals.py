"""Typed refusals of analysis routes, on top of the single v1.6.0 lookup `core.refusals` (ids declared by the
extensions/ws_* modules, hook REFUSALS).

- `RouteRefusal` is a `core.refusals.Refused` that is also an `AnalysisInputError`, so every surface that already
  reports input errors before R (Analysis Builder, workspaces) shows the typed refusal (reason, detail, id,
  alternative) and nothing is computed.
- A refusal decided INSIDE a generated R script returns `refusal = list(id = , detail = )` instead of tables;
  `analysis.framework.run_analysis` types it with `typed()` (status INVALID, values["refusal"]). Unknown ids fail
  closed (KeyError).
"""
from __future__ import annotations

from typing import Any

from ..core.refusals import Refused, lookup
from .framework import AnalysisInputError


class RouteRefusal(Refused, AnalysisInputError):
    """A typed refusal raised before any computation."""

    @property
    def refusal_id(self) -> str:
        return self.rid


def text(refusal_id: str, detail: str = "") -> str:
    return Refused(refusal_id, detail).text()


def typed(raw_refusal: Any) -> dict[str, Any]:
    """The typed record of a refusal returned by a generated R script (`list(id = , detail = )`)."""
    if not isinstance(raw_refusal, dict) or not isinstance(raw_refusal.get("id"), str):
        raise ValueError(f"malformed refusal from R: {raw_refusal!r}")
    detail = raw_refusal.get("detail") or ""
    if isinstance(detail, list):
        detail = " ".join(map(str, detail))
    d = lookup(raw_refusal["id"])
    return {"id": d.rid, "reason": d.reason, "detail": str(detail), "alternative": d.alternative}
