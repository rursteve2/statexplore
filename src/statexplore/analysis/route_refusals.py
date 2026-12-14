"""Typed route refusals of the v1.6.0 method routes (stable id + visible reason + supported alternative).

A route module registers its refusal / flag records here once (`register`). A refusal raised before R
(`RouteRefusal`, an AnalysisInputError) and a refusal decided inside the generated R script (the body returns
`refusal = list(id, detail)` instead of tables; analysis.framework.run_analysis types it through `typed`) carry the
same record. Unknown ids fail closed (KeyError), so a script can never invent an untyped refusal.

Kinds: ``refusal`` (nothing is computed for the request / the named coefficient), ``warning`` (a flag attached to a
computed result, e.g. a changed-N deletion table).
"""
from __future__ import annotations

from dataclasses import dataclass
from types import MappingProxyType
from typing import Any, Mapping

from .framework import AnalysisInputError

KINDS = ("refusal", "warning")


@dataclass(frozen=True)
class RouteRefusalRecord:
    refusal_id: str
    kind: str
    reason: str
    alternative: str

    def as_dict(self, detail: str = "") -> dict[str, Any]:
        return {"id": self.refusal_id, "kind": self.kind, "reason": self.reason, "detail": detail,
                "alternative": self.alternative}


_RECORDS: dict[str, RouteRefusalRecord] = {}


def register(records: Mapping[str, tuple[str, str, str]]) -> Mapping[str, RouteRefusalRecord]:
    """Register `id -> (kind, reason, alternative)`; re-registering an id with different text is an error."""
    out = {}
    for rid, (kind, reason, alt) in records.items():
        if kind not in KINDS:
            raise ValueError(f"{rid}: unknown kind {kind!r}")
        rec = RouteRefusalRecord(rid, kind, reason, alt)
        if rid in _RECORDS and _RECORDS[rid] != rec:
            raise ValueError(f"refusal id {rid!r} registered twice with different text")
        _RECORDS[rid] = rec
        out[rid] = rec
    return MappingProxyType(out)


def lookup(refusal_id: str) -> RouteRefusalRecord:
    return _RECORDS[refusal_id]          # KeyError: unknown id (fail closed)


def known(refusal_id: str) -> bool:
    return refusal_id in _RECORDS


def text(refusal_id: str, detail: str = "") -> str:
    """The visible line: reason, call-specific detail, supported alternative and the stable id."""
    r = lookup(refusal_id)
    d = f" {detail.strip()}" if detail and detail.strip() else ""
    return f"{r.reason}{d} Supported alternative: {r.alternative} [{r.refusal_id}]"


class RouteRefusal(AnalysisInputError):
    """A typed refusal raised before any computation."""

    def __init__(self, refusal_id: str, detail: str = ""):
        self.record = lookup(refusal_id)
        self.refusal_id = refusal_id
        self.detail = detail
        super().__init__(text(refusal_id, detail))

    def as_dict(self) -> dict[str, Any]:
        return self.record.as_dict(self.detail)


def typed(raw_refusal: Any) -> dict[str, Any]:
    """The typed record of a refusal returned by a generated R script (`list(id = , detail = )`)."""
    if not isinstance(raw_refusal, dict) or not isinstance(raw_refusal.get("id"), str):
        raise ValueError(f"malformed refusal from R: {raw_refusal!r}")
    detail = raw_refusal.get("detail") or ""
    if isinstance(detail, list):
        detail = " ".join(map(str, detail))
    return lookup(raw_refusal["id"]).as_dict(str(detail))
